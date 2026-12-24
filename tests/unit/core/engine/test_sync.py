"""The sync attempt engine end-to-end over fakes: same loop, blocking IO.

The integration suite proves the engine against real clients; this file pins
the loop's decision points deterministically - admission, retries, redirects,
deadlines, aborts and the telemetry that must survive each of them.
"""

from __future__ import annotations

import threading
import time

import pytest

from clientwright.core.config import CircuitBreakerConfig, PoolConfig, RedirectMode, TimeoutConfig
from clientwright.core.contracts.adapter import AdapterDeps
from clientwright.core.errors import CircuitOpenError, DeadlineExceededError
from clientwright.core.model import ConnMetrics, FailureKind, Outcome
from clientwright.core.policy.circuit import CircuitState
from clientwright.core.testing import ManualClock
from tests.helpers.engine import (
    EngineRequest,
    FixedDeadlineSource,
    Harness,
    ScriptedSend,
    as_sync_send,
    fast_retry,
    make_config,
    redirect_response,
)
from tests.helpers.telemetry import RecordingTracer
from tests.helpers.views import FakeResponse


def test__success__returns_native_response_and_closes_telemetry() -> None:
    harness = Harness(make_config(), sync=True)
    result = harness.engine.run(EngineRequest(), as_sync_send(ScriptedSend(FakeResponse(200))))
    assert result.status_code == 200
    assert harness.call_outcomes == ["success"]
    assert harness.metrics.inflight_balance == 0
    assert harness.normalizer.wrapped_streams == 1


def test__503_then_200__retries_discards_and_rewinds() -> None:
    harness = Harness(make_config(), sync=True)
    script = ScriptedSend(FakeResponse(503), FakeResponse(200))
    result = harness.engine.run(EngineRequest(), as_sync_send(script))
    assert result.status_code == 200
    assert harness.attempt_outcomes == ["status", "success"]
    assert harness.normalizer.discards == 1
    assert harness.normalizer.rewinds == 1


def test__307__rewinds_the_body_before_the_next_hop() -> None:
    harness = Harness(make_config(), sync=True)
    script = ScriptedSend(FakeResponse(307, {"Location": "/next"}), FakeResponse(200))
    harness.engine.run(EngineRequest(method="PUT"), as_sync_send(script))
    assert harness.normalizer.rewinds == 1


def test__ambient_budget_pre_expired__raises_before_any_send() -> None:
    deps = AdapterDeps(deadline_source=FixedDeadlineSource(0.0))
    harness = Harness(make_config(), deps=deps, sync=True)
    script = ScriptedSend()
    with pytest.raises(DeadlineExceededError):
        harness.engine.run(EngineRequest(), as_sync_send(script))
    assert script.sent == 0
    assert harness.call_outcomes == ["total_timeout"]


def test__base_exception__aborts_the_breaker_instead_of_failing_it() -> None:
    config = make_config(retry=None, circuit_breaker=CircuitBreakerConfig(fail_threshold=1))
    harness = Harness(config, sync=True)
    with pytest.raises(KeyboardInterrupt):
        harness.engine.run(EngineRequest(), as_sync_send(ScriptedSend(KeyboardInterrupt())))
    assert harness.runtime.circuits is not None
    state = next(iter(harness.runtime.circuits.snapshot().values()))
    assert state.failures == 0


def test__call_from_before_the_outage__does_not_close_the_circuit() -> None:
    config = make_config(retry=None, circuit_breaker=CircuitBreakerConfig(fail_threshold=1, recovery_timeout=5.0))
    clock = ManualClock()
    harness = Harness(config, clock=clock, sync=True)
    circuits = harness.runtime.circuits
    assert circuits is not None

    def slow_send(request: EngineRequest) -> FakeResponse:
        key = request.info.circuit_key(CircuitBreakerConfig().key)
        circuits.record(key, Outcome(kind=FailureKind.CONNECT_ERROR))  # someone else's call fails: OPEN
        clock.advance(6.0)
        circuits.check(key)  # and another one becomes the probe
        return FakeResponse(200)

    harness.engine.run(EngineRequest(), slow_send)
    assert next(iter(circuits.snapshot().values())).state is CircuitState.HALF_OPEN


def test__open_circuit__rejects_without_a_send() -> None:
    config = make_config(retry=None, circuit_breaker=CircuitBreakerConfig(fail_threshold=1))
    harness = Harness(config, sync=True)
    with pytest.raises(ConnectionError):
        harness.engine.run(EngineRequest(), as_sync_send(ScriptedSend(ConnectionError("boom"))))
    rejected = ScriptedSend()
    with pytest.raises(CircuitOpenError):
        harness.engine.run(EngineRequest(), as_sync_send(rejected))
    assert rejected.sent == 0


def test__retry_budget_exhausted__returns_response_with_sentinel() -> None:
    harness = Harness(make_config(retry=fast_retry(budget_ratio=0.1)), sync=True)
    budgets = harness.runtime.retry_budgets
    assert budgets is not None
    origin = EngineRequest().info.origin
    budgets.earn(origin)
    while budgets.try_spend(origin):
        pass
    result = harness.engine.run(EngineRequest(), as_sync_send(ScriptedSend(FakeResponse(503))))
    assert result.status_code == 503
    assert harness.skip_reasons == ["budget"]


def test__native_mode__returns_redirect_response_untouched() -> None:
    config = make_config(retry=None, redirects=RedirectMode.NATIVE)
    harness = Harness(config, sync=True)
    request = EngineRequest()
    result = harness.engine.run(request, as_sync_send(ScriptedSend(redirect_response("/next"))))
    assert result.status_code == 302
    assert request.retargets == []


def test__owned_hop__follows_and_strips_cross_origin_credentials() -> None:
    harness = Harness(make_config(), sync=True)
    request = EngineRequest(url="http://a.example/x", headers={"authorization": "secret", "accept": "json"})
    script = ScriptedSend(redirect_response("http://b.example/y"), FakeResponse(200))
    result = harness.engine.run(request, as_sync_send(script))
    assert result.status_code == 200
    _, _, hop_headers = script.calls[1]
    assert "authorization" not in hop_headers
    assert hop_headers["accept"] == "json"


def test__call_error_from_below__classified_not_wrapped() -> None:
    harness = Harness(make_config(retry=None), sync=True)
    with pytest.raises(DeadlineExceededError):
        harness.engine.run(EngineRequest(), as_sync_send(ScriptedSend(DeadlineExceededError(1.0))))
    assert harness.call_outcomes == ["total_timeout"]


def test__no_free_slot__total_deadline_ends_the_wait() -> None:
    config = make_config(
        retry=None,
        timeout=TimeoutConfig(total=0.1),
        pool=PoolConfig(max_connections_per_host=1),
        circuit_breaker=CircuitBreakerConfig(fail_threshold=1),
    )
    harness = Harness(config, sync=True)
    assert harness.runtime.sync_limiter is not None
    script = ScriptedSend(FakeResponse(200))
    raised: list[BaseException] = []

    def queued_call() -> None:
        try:
            harness.engine.run(EngineRequest(), as_sync_send(script))
        except DeadlineExceededError as error:
            raised.append(error)

    with harness.runtime.sync_limiter.acquire(EngineRequest().info.origin):
        # A thread, so that a wait without a limit fails the test instead of hanging it.
        thread = threading.Thread(target=queued_call, daemon=True)
        thread.start()
        thread.join(timeout=2.0)
        assert len(raised) == 1
    assert script.sent == 0
    assert harness.call_outcomes == ["total_timeout"]
    result = harness.engine.run(EngineRequest(), as_sync_send(script))
    assert result.status_code == 200


def test__budget_spent_before_the_first_send__does_not_trip_the_breaker() -> None:
    config = make_config(retry=None, circuit_breaker=CircuitBreakerConfig(fail_threshold=1))
    harness = Harness(config, deps=AdapterDeps(deadline_source=FixedDeadlineSource(0.0)), sync=True)
    with pytest.raises(DeadlineExceededError):
        harness.engine.run(EngineRequest(), as_sync_send(ScriptedSend()))
    assert harness.runtime.circuits is not None
    assert next(iter(harness.runtime.circuits.snapshot().values())).failures == 0


def test__per_origin_limiter__bounds_concurrent_sends_across_threads() -> None:
    config = make_config(retry=None, pool=PoolConfig(max_connections_per_host=1))
    harness = Harness(config, sync=True)
    lock = threading.Lock()
    active = 0
    peak = 0

    def send(request: EngineRequest) -> FakeResponse:
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.05)
        with lock:
            active -= 1
        return FakeResponse(200)

    threads = [threading.Thread(target=lambda: harness.engine.run(EngineRequest(), send)) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert peak == 1


def test__conn_metrics__land_on_the_attempt_and_the_call_span() -> None:
    tracer = RecordingTracer()
    conn = ConnMetrics(dns=0.01, connect=0.02, reused=True)
    harness = Harness(make_config(), sync=True, tracer=tracer, conn=conn)
    harness.engine.run(EngineRequest(), as_sync_send(ScriptedSend(FakeResponse(200))))
    attributes = tracer.spans[0].attributes
    assert attributes["http.connection.dns_duration"] == 0.01
    assert attributes["http.connection.connect_duration"] == 0.02
    assert attributes["http.connection.reused"] is True


def test__redirect_to_an_unparsable_location__discards_the_response() -> None:
    harness = Harness(make_config(), sync=True)
    with pytest.raises(ValueError):
        harness.engine.run(EngineRequest(), as_sync_send(ScriptedSend(redirect_response("http://[::1"))))
    assert harness.normalizer.discards == 1
