"""The session's cookie jar on owned redirect hops, as ``Session.resolve_redirects`` treats it."""

from __future__ import annotations

from ...core.contracts.message import RequestView, ResponseView
from ._imports import requests


class SessionCookies:
    """Bound to the session right after the builder creates it."""

    __slots__ = ("session",)

    def __init__(self) -> None:
        self.session: requests.Session | None = None

    def store(self, request: RequestView, response: ResponseView) -> None:
        assert self.session is not None
        requests.cookies.extract_cookies_to_jar(self.session.cookies, request.native, response.native.raw)
        # The prepared request has a jar of its own: the session's cookies plus
        # the per-request ``cookies=``, which travel along the whole chain.
        requests.cookies.extract_cookies_to_jar(self._own_jar(request), request.native, response.native.raw)

    def apply(self, request: RequestView) -> None:
        assert self.session is not None
        jar = requests.cookies.merge_cookies(self._own_jar(request), self.session.cookies)
        # prepare_cookies() leaves a header that is already there alone.
        request.headers.pop("Cookie", None)
        request.native.prepare_cookies(jar)

    @staticmethod
    def _own_jar(request: RequestView) -> requests.cookies.RequestsCookieJar:
        native = request.native
        if native._cookies is None:  # a PreparedRequest filled in by hand
            native._cookies = requests.cookies.RequestsCookieJar()
        return native._cookies  # type: ignore[no-any-return]


__all__ = ["SessionCookies"]
