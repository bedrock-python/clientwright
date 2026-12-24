"""Cookies on owned redirects: what the server sees must match the SDK's own follower.

urllib3 is absent on purpose: it has no cookie jar.
"""

from __future__ import annotations

import importlib
from collections.abc import Iterator
from typing import Any

import pytest

from clientwright import ClientConfig, RedirectMode
from clientwright.core.native import NativeOptions
from tests.helpers.drivers import adapter_params, fresh_deps, get_driver
from tests.helpers.scripted_server import Reply, ScriptedServer, SeenRequest

ASYNC_WITH_JAR = ("httpx", "httpx2", "aiohttp")
SYNC_WITH_JAR = ("httpx-sync", "requests")
MODES = [RedirectMode.OWNED, RedirectMode.NATIVE]

HERE, ELSEWHERE = "127.0.0.1", "localhost"  # one server, two cookie hosts

ROUTES = {
    "/login": Reply(302, (("Location", "/home"), ("Set-Cookie", "sid=abc; Path=/"))),
    "/login-secure": Reply(302, (("Location", "/home"), ("Set-Cookie", "sid=abc; Path=/; Secure"))),
    "/logout": Reply(302, (("Location", "/home"), ("Set-Cookie", "sid=; Path=/; Max-Age=0"))),
    "/set": Reply(200, (("Set-Cookie", "sid=here; Path=/"),)),
    "/set-elsewhere": Reply(200, (("Set-Cookie", "sid=elsewhere; Path=/"),)),
    "/private/set": Reply(200, (("Set-Cookie", "key=1; Path=/private"),)),
    "/private/out": Reply(302, (("Location", "/home"),)),
    "/in": Reply(302, (("Location", "/private/page"),)),
    "/loop": Reply(302, (("Location", "/loop"), ("Set-Cookie", "sid=loop; Path=/"))),
}


@pytest.fixture
def server() -> Iterator[ScriptedServer]:
    def reply(request: SeenRequest) -> Reply:
        if request.path == "/leave":
            return Reply(302, (("Location", server.url(ELSEWHERE) + "/landed"),))
        return ROUTES.get(request.path, Reply())

    with ScriptedServer(reply) as server:
        yield server


def config_for(name: str, mode: RedirectMode) -> ClientConfig:
    native = NativeOptions()
    if name == "aiohttp":
        # The default jar ignores IP hosts.
        native = NativeOptions(
            slots={"session": {"cookie_jar": importlib.import_module("aiohttp").CookieJar(unsafe=True)}}
        )
    return ClientConfig(service_name="cookies", redirects=mode, native=native, max_redirects=3)


class Visit:
    """One GET: the host, the path and the cookies the caller adds to it."""

    def __init__(self, path: str, host: str = HERE, **caller: Any) -> None:
        self.path = path
        self.host = host
        self.caller = caller


# scenario -> visits, then the cookies expected on each request of the last visit
SCENARIOS = {
    "login": ([Visit("/login")], [set(), {"sid=abc"}]),
    "login is kept": ([Visit("/login"), Visit("/home")], [{"sid=abc"}]),
    "logout": ([Visit("/set"), Visit("/logout")], [{"sid=here"}, set()]),
    "secure cookie over http": ([Visit("/login-secure")], [set(), set()]),
    "jar cookie, other host": ([Visit("/set"), Visit("/leave")], [{"sid=here"}, set()]),
    "jar cookie of the other host": (
        [Visit("/set"), Visit("/set-elsewhere", ELSEWHERE), Visit("/leave")],
        [{"sid=here"}, {"sid=elsewhere"}],
    ),
    "hand-set cookie, other host": (
        [Visit("/set"), Visit("/leave", headers={"Cookie": "mine=1"})],
        None,  # the first request differs per SDK, see the test below for the second
    ),
    "leaves the cookie path": ([Visit("/private/set"), Visit("/private/out")], [{"key=1"}, set()]),
    "enters the cookie path": ([Visit("/private/set"), Visit("/in")], [set(), {"key=1"}]),
    "hand-set cookie, same host": ([Visit("/set"), Visit("/login", headers={"Cookie": "mine=1"})], None),
}


def cookies_of(seen: SeenRequest) -> set[str]:
    return {pair.strip() for pair in seen.headers.get("cookie", "").split(";") if pair.strip()}


async def replay(name: str, mode: RedirectMode, visits: list[Visit], server: ScriptedServer) -> list[set[str]]:
    """Cookies on each request of the last visit."""
    driver = get_driver(name)
    _, deps = fresh_deps()
    client = driver.build(config_for(name, mode), deps)
    for visit in visits:
        server.seen.clear()
        result = client.get(server.url(visit.host) + visit.path, **visit.caller)
        if name in ASYNC_WITH_JAR:
            await result
    closed = driver.close(client)
    if name in ASYNC_WITH_JAR:
        await closed
    return [cookies_of(seen) for seen in server.seen]


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("adapter_name", adapter_params(ASYNC_WITH_JAR + SYNC_WITH_JAR))
async def test__owned_hops__carry_the_cookies_the_sdk_would(
    adapter_name: str, scenario: str, server: ScriptedServer
) -> None:
    visits, expected = SCENARIOS[scenario]
    owned = await replay(adapter_name, RedirectMode.OWNED, visits, server)
    native = await replay(adapter_name, RedirectMode.NATIVE, visits, server)
    assert owned == native
    if expected is not None:
        assert owned == expected


@pytest.mark.parametrize("adapter_name", adapter_params(ASYNC_WITH_JAR + SYNC_WITH_JAR))
async def test__no_cookie_reaches_another_host(adapter_name: str, server: ScriptedServer) -> None:
    visits = [Visit("/set"), Visit("/leave", headers={"Cookie": "mine=1"})]
    _, landed = await replay(adapter_name, RedirectMode.OWNED, visits, server)
    assert landed == set()


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("adapter_name", adapter_params(("requests", "aiohttp")))
async def test__per_request_cookies__stay_on_the_same_host(
    adapter_name: str, mode: RedirectMode, server: ScriptedServer
) -> None:
    _, home = await replay(adapter_name, mode, [Visit("/login", cookies={"mine": "1"})], server)
    assert home == {"mine=1", "sid=abc"}


@pytest.mark.parametrize("adapter_name", adapter_params(ASYNC_WITH_JAR + SYNC_WITH_JAR))
async def test__redirect_loop__still_keeps_the_cookie(adapter_name: str, server: ScriptedServer) -> None:
    driver = get_driver(adapter_name)
    _, deps = fresh_deps()
    client = driver.build(config_for(adapter_name, RedirectMode.OWNED), deps)
    is_async = adapter_name in ASYNC_WITH_JAR
    with pytest.raises(driver.family_errors()):
        looped = client.get(server.url() + "/loop")
        if is_async:
            await looped
    server.seen.clear()
    after = client.get(server.url() + "/home")
    if is_async:
        await after
    closed = driver.close(client)
    if is_async:
        await closed
    assert cookies_of(server.seen[0]) == {"sid=loop"}


@pytest.mark.parametrize("adapter_name", adapter_params(("httpx-sync", "requests")))
def test__reassigned_jar__is_the_one_in_use(adapter_name: str, server: ScriptedServer) -> None:
    driver = get_driver(adapter_name)
    _, deps = fresh_deps()
    client = driver.build(config_for(adapter_name, RedirectMode.OWNED), deps)
    replacement = type(client.cookies)()
    client.cookies = replacement
    client.get(server.url() + "/login")
    driver.close(client)
    assert dict(client.cookies) == {"sid": "abc"}
    assert cookies_of(server.seen[-1]) == {"sid=abc"}
