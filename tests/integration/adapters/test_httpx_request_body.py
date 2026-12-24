"""A streamed request body that raises: its own error must reach the caller."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator

import pytest

pytest.importorskip("httpx", reason="requires the [httpx] extra")

import clientwright
from clientwright import AdapterDeps
from clientwright.core.testing import OriginServer, RecordingMetrics

from ..conftest import base_config


def test__body_generator_fails__its_own_error_reaches_the_caller_sync(
    origin: OriginServer, metrics: RecordingMetrics, deps: AdapterDeps
) -> None:
    def rows() -> Iterator[bytes]:
        yield b"first"
        raise LookupError("row 2 is gone")

    client = clientwright.build_sync("httpx", base_config(origin), deps)
    with pytest.raises(LookupError, match="row 2 is gone"):
        client.put("/echo", content=rows())
    client.close()
    assert origin.requests == []
    assert metrics.inflight_balance == 0


async def test__body_generator_fails__its_own_error_reaches_the_caller(
    origin: OriginServer, metrics: RecordingMetrics, deps: AdapterDeps
) -> None:
    async def rows() -> AsyncIterator[bytes]:
        yield b"first"
        raise LookupError("row 2 is gone")

    client = clientwright.build("httpx", base_config(origin), deps)
    with pytest.raises(LookupError, match="row 2 is gone"):
        await client.put("/echo", content=rows())
    await client.aclose()
    assert origin.requests == []
    assert metrics.inflight_balance == 0
