from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import pytest

from forge.core.types import Result, Status, Target
from forge.modules.recon.tcp_scan import TcpScanModule, parse_ports


def test_parse_ports_valid() -> None:
    assert parse_ports("80") == [80]
    assert parse_ports("22,80,443") == [22, 80, 443]
    assert parse_ports("1-3") == [1, 2, 3]
    assert parse_ports("80,1-3,80") == [1, 2, 3, 80]


@pytest.mark.parametrize("spec", ["0", "70000", "abc", "", "5-1"])
def test_parse_ports_invalid(spec: str) -> None:
    with pytest.raises(ValueError):
        parse_ports(spec)


async def _with_server(
    body: Callable[[int], Awaitable[Result]],
) -> tuple[int, Result]:
    server = await asyncio.start_server(lambda r, w: w.close(), "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    try:
        return port, await body(port)
    finally:
        server.close()
        await server.wait_closed()


def test_run_finds_open_port() -> None:
    async def body(port: int) -> Result:
        module = TcpScanModule()
        module.set("ports", f"{port},{port + 1}")
        module.set("timeout", "0.3")
        return await module.run(Target("127.0.0.1"))

    port, result = asyncio.run(_with_server(body))
    assert result.status == Status.SUCCESS
    assert result.module == "recon/tcp_scan"
    assert result.data["ports_scanned"] == 2
    assert port in result.data["open"]


def test_run_explicit_target_port() -> None:
    async def body(port: int) -> Result:
        module = TcpScanModule()
        module.set("ports", "1-5")
        module.set("timeout", "0.3")
        return await module.run(Target("127.0.0.1", port))

    port, result = asyncio.run(_with_server(body))
    assert result.status == Status.SUCCESS
    assert result.data["ports_scanned"] == 1
    assert result.data["open"] == [port]


def test_run_invalid_timeout() -> None:
    module = TcpScanModule()
    module.set("timeout", "xx")
    result = asyncio.run(module.run(Target("127.0.0.1", 9)))
    assert result.status == Status.ERROR
