"""The session's cookie jar on owned redirect hops, as ``ClientSession._request`` treats it."""

from __future__ import annotations

from ...core.contracts.message import RequestView, ResponseView
from ._imports import aiohttp


class SessionCookies:
    """Stateless: every ``ClientRequest`` knows the session it came from."""

    __slots__ = ()

    def store(self, request: RequestView, response: ResponseView) -> None:
        jar = request.native.session.cookie_jar
        # aiohttp has merged the jar into the Cookie header by now. Take the
        # jar's part out, or a cookie limited to the old path would travel on;
        # what is left came from the caller.
        headers = request.native.headers
        header = ";".join(headers.popall("Cookie", ()))
        if header:
            from_jar = {
                f"{name}={morsel.coded_value}" for name, morsel in jar.filter_cookies(request.native.url).items()
            }
            from_caller = [pair for pair in map(str.strip, header.split(";")) if pair not in from_jar]
            if from_caller:
                headers["Cookie"] = "; ".join(from_caller)
        self._update(jar, response.native)

    @staticmethod
    def _update(jar: aiohttp.abc.AbstractCookieJar, response: aiohttp.ClientResponse) -> None:
        update = getattr(jar, "update_cookies_from_headers", None)
        if update is None:  # pragma: no cover - early aiohttp 3.12
            jar.update_cookies(response.cookies, response.url)
            return
        # The raw headers keep two cookies of one name but different paths.
        update(response.headers.getall("Set-Cookie", ()), response.url)

    def apply(self, request: RequestView) -> None:
        native = request.native
        native.update_cookies(native.session.cookie_jar.filter_cookies(native.url))


__all__ = ["SessionCookies"]
