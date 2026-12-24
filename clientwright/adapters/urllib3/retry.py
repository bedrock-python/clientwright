"""``RetryConfig`` expressed as ``urllib3.util.Retry`` for DELEGATED mode.

urllib3 runs the loop, and ``Retry`` has no parameter for some of what the
config and the call site promise. ``DelegatedRetry`` keeps those promises from
the inside: it is asked before every repeat.
"""

from __future__ import annotations

from collections.abc import Collection
from types import TracebackType
from typing import Any, Self

from ...core.config import RetryConfig
from ...core.model import IDEMPOTENT_METHODS, FailureKind, RequestInfo
from ...core.policy.budget import Deadline
from ._imports import Retry, Timeout, urllib3
from .classify import classify_error

# urllib3 reads an empty ``allowed_methods`` as "any method", hence a set that
# is not empty and matches nothing.
_NO_METHOD = frozenset({""})


class DelegatedRetry(Retry):
    # A Retry-After header alone does not make a status retryable, only
    # ``retryable_status`` does.
    RETRY_AFTER_STATUS_CODES = frozenset()

    kinds: Collection[FailureKind] = ()
    retry_after_cap: float = float("inf")
    deadline: Deadline | None = None

    def new(self, **kw: Any) -> Self:
        clone = super().new(**kw)
        clone.kinds = self.kinds
        clone.retry_after_cap = self.retry_after_cap
        clone.deadline = self.deadline
        return clone

    def for_call(self, info: RequestInfo, deadline: Deadline) -> Self:
        """The same rules, bound to one logical call."""
        call = self.new()
        call.deadline = deadline
        # As in the owned policy: a flag that disagrees with the method's
        # default is the call site talking, and it decides.
        if info.idempotent != (info.method in IDEMPOTENT_METHODS):
            call.allowed_methods = None if info.idempotent else _NO_METHOD
            if not info.idempotent:
                call.kinds = ()  # urllib3 repeats a failed connect for any method
        return call

    def parse_retry_after(self, retry_after: str) -> float:
        return min(super().parse_retry_after(retry_after), self.retry_after_cap)

    def get_retry_after(self, response: urllib3.BaseHTTPResponse) -> float | None:
        try:
            return super().get_retry_after(response)
        except urllib3.exceptions.InvalidHeader:
            return None  # an unreadable header must not cost the caller the response

    def increment(
        self,
        method: str | None = None,
        url: str | None = None,
        response: urllib3.BaseHTTPResponse | None = None,
        error: Exception | None = None,
        _pool: urllib3.connectionpool.ConnectionPool | None = None,
        _stacktrace: TracebackType | None = None,
    ) -> Self:
        if error is not None and classify_error(error) not in self.kinds:
            raise error.with_traceback(_stacktrace)
        following = super().increment(method, url, response, error, _pool, _stacktrace)
        remaining = self.deadline.remaining() if self.deadline is not None else None
        if remaining is not None and following._longest_wait(response) >= remaining:
            # Out of budget. urllib3 turns this into the last response, if there is one.
            reason = error or urllib3.exceptions.ResponseError("the total deadline leaves no room for a repeat")
            raise urllib3.exceptions.MaxRetryError(_pool, url or "", reason) from error  # type: ignore[arg-type]
        return following

    def _longest_wait(self, response: urllib3.BaseHTTPResponse | None) -> float:
        """What urllib3 may sleep before the repeat; its jitter is drawn later."""
        if self.respect_retry_after_header and response is not None:
            retry_after = self.get_retry_after(response)
            if retry_after:
                return retry_after
        return min(self.get_backoff_time() + self.backoff_jitter, float(self.backoff_max))


class DeadlineTimeout(Timeout):
    """Phase timeouts that shrink with the total: urllib3 clones them for every attempt."""

    def __init__(self, deadline: Deadline, connect: float | None, read: float | None) -> None:
        super().__init__(connect=connect, read=read)
        self._deadline = deadline

    def clone(self) -> Timeout:
        remaining = self._deadline.remaining()
        # urllib3 rejects a total of zero; increment() ends the loop a step later.
        total = None if remaining is None else max(remaining, 0.001)
        return Timeout(connect=self._connect, read=self._read, total=total)


def translate_retry(retry: RetryConfig, max_redirects: int) -> DelegatedRetry:
    """Express RetryConfig as urllib3.util.Retry for DELEGATED mode.

    urllib3's exponential backoff base is fixed at 2 and it keeps no budget per
    origin; ``multiplier`` and ``budget_ratio`` are not translated (declared in
    the capabilities notes).
    """
    native = DelegatedRetry(
        total=retry.max_attempts - 1,
        redirect=max_redirects,
        backoff_factor=retry.initial_backoff,
        backoff_max=retry.max_backoff,
        backoff_jitter=retry.jitter * retry.initial_backoff,
        status_forcelist=set(retry.retryable_status),
        allowed_methods=frozenset(retry.methods) or _NO_METHOD,
        respect_retry_after_header=retry.respect_retry_after,
        raise_on_status=False,
        raise_on_redirect=False,
    )
    native.kinds = retry.retryable_kinds
    native.retry_after_cap = retry.retry_after_max
    return native


__all__ = ["DeadlineTimeout", "DelegatedRetry", "translate_retry"]
