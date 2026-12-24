"""RetryMode.DELEGATED: urllib3 runs the loop, the config and the call site still decide."""

from __future__ import annotations

import time
from dataclasses import replace

import pytest

urllib3 = pytest.importorskip("urllib3", reason="requires the [urllib3] extra")

import clientwright  # noqa: E402
from clientwright import AdapterDeps, ClientConfig, RetryConfig, TimeoutConfig  # noqa: E402
from clientwright.adapters.urllib3 import call_options  # noqa: E402
from clientwright.core.config import RetryMode  # noqa: E402
from clientwright.core.testing import OriginServer  # noqa: E402

DELEGATED = RetryConfig(max_attempts=3, initial_backoff=0.01, jitter=0.0, mode=RetryMode.DELEGATED)


def build(deps: AdapterDeps, retry: RetryConfig = DELEGATED, **overrides: object) -> urllib3.PoolManager:
    config = ClientConfig(service_name="conformance", retry=retry, **overrides)  # type: ignore[arg-type]
    return clientwright.build_sync("urllib3", config, deps)


def test__retry_after_is_capped(origin: OriginServer, deps: AdapterDeps) -> None:
    manager = build(deps, replace(DELEGATED, retry_after_max=0.05))
    started = time.monotonic()
    response = manager.request("GET", origin.url + "/retry-after/2")
    assert response.status == 503
    assert origin.request_count("/retry-after/2") == 3
    assert time.monotonic() - started < 1.0
    manager.clear()


def test__wait_that_does_not_fit_the_total__returns_the_response(origin: OriginServer, deps: AdapterDeps) -> None:
    manager = build(deps, timeout=TimeoutConfig(total=0.5))
    started = time.monotonic()
    response = manager.request("GET", origin.url + "/retry-after/2")
    assert response.status == 503
    assert origin.request_count("/retry-after/2") == 1
    assert time.monotonic() - started < 0.5
    manager.clear()


def test__attempts_share_the_total(origin: OriginServer, deps: AdapterDeps) -> None:
    manager = build(deps, timeout=TimeoutConfig(total=0.8, read=0.5))
    started = time.monotonic()
    with pytest.raises(urllib3.exceptions.MaxRetryError) as excinfo:
        manager.request("GET", origin.url + "/slow/2")
    assert isinstance(excinfo.value.reason, urllib3.exceptions.ReadTimeoutError)
    assert 0.5 < time.monotonic() - started < 1.1  # 0.5 for the first attempt, 0.3 for the second
    assert origin.request_count("/slow/2") == 2
    manager.clear()


@pytest.mark.parametrize(
    ("method", "idempotent", "sent"), [("GET", False, 1), ("GET", True, 3), ("POST", None, 1), ("POST", True, 3)]
)
def test__call_site_flag_decides(
    origin: OriginServer, deps: AdapterDeps, method: str, idempotent: bool | None, sent: int
) -> None:
    manager = build(deps)
    with call_options(idempotent=idempotent):
        response = manager.request(method, origin.url + "/status/503")
    assert response.status == 503
    assert origin.request_count("/status/503") == sent
    manager.clear()


def test__no_method_allowed__nothing_is_repeated(origin: OriginServer, deps: AdapterDeps) -> None:
    # urllib3 itself reads an empty set as "any method".
    manager = build(deps, replace(DELEGATED, methods=frozenset()))
    assert manager.request("POST", origin.url + "/status/503").status == 503
    assert origin.request_count("/status/503") == 1
    manager.clear()


def test__only_the_configured_failures_are_repeated(origin: OriginServer, deps: AdapterDeps) -> None:
    config = replace(DELEGATED, retryable_kinds=frozenset(), retryable_status=frozenset())
    manager = build(deps, config)
    with pytest.raises(urllib3.exceptions.ProtocolError):
        manager.request("GET", origin.url + "/disconnect")
    assert origin.request_count("/disconnect") == 1
    assert manager.request("GET", origin.url + "/retry-after/0").status == 503
    assert origin.request_count("/retry-after/0") == 1
    manager.clear()
