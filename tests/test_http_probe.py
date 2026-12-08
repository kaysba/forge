from __future__ import annotations

import asyncio
import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from forge.core.types import Status, Target
from forge.modules.recon.http_probe import HttpProbeModule

TITLE = "Forge Lab Page"


class _Handler(BaseHTTPRequestHandler):
    def _respond(self, head: bool) -> None:
        if self.path == "/":
            body = f"<html><head><title> {TITLE} </title></head><body>ok</body></html>".encode()
            code = 200
        else:
            body = b"not found"
            code = 404
        self.send_response(code)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def do_GET(self) -> None:
        self._respond(False)

    def do_HEAD(self) -> None:
        self._respond(True)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def port() -> Iterator[int]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _module(**opts: str) -> HttpProbeModule:
    mod = HttpProbeModule()
    mod.set("timeout", "2")
    for k, v in opts.items():
        mod.set(k, v)
    return mod


def test_get_ok(port: int) -> None:
    res = asyncio.run(_module().run(Target("127.0.0.1", port)))
    assert res.status == Status.SUCCESS
    assert res.data["status"] == 200
    assert res.data["title"] == TITLE
    assert res.data["server"]
    assert res.module == "recon/http_probe"


def test_404_is_success(port: int) -> None:
    res = asyncio.run(_module(path="/nope").run(Target("127.0.0.1", port)))
    assert res.status == Status.SUCCESS
    assert res.data["status"] == 404


def test_head_no_title(port: int) -> None:
    res = asyncio.run(_module(method="HEAD").run(Target("127.0.0.1", port)))
    assert res.status == Status.SUCCESS
    assert res.data["status"] == 200
    assert res.data["title"] is None


def test_unreachable_is_failure() -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        closed = s.getsockname()[1]
    res = asyncio.run(_module().run(Target("127.0.0.1", closed)))
    assert res.status == Status.FAILURE


def test_invalid_timeout() -> None:
    res = asyncio.run(_module(timeout="xx").run(Target("127.0.0.1", 1)))
    assert res.status == Status.ERROR


def test_invalid_scheme() -> None:
    res = asyncio.run(_module(scheme="ftp").run(Target("127.0.0.1", 1)))
    assert res.status == Status.ERROR
