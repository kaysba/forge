from __future__ import annotations

import asyncio
import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from forge.core.types import Status, Target
from forge.modules.recon.dir_enum import DirEnumModule


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/admin":
            self.send_response(200)
        elif self.path == "/secret":
            self.send_response(403)
        elif self.path == "/old":
            self.send_response(301)
            self.send_header("Location", "/admin")
        else:
            self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def server() -> Iterator[int]:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        yield httpd.server_address[1]
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=2)


def _module(**opts: object) -> DirEnumModule:
    mod = DirEnumModule()
    mod.set("timeout", "1.0")
    for k, v in opts.items():
        mod.set(k, v)
    return mod


def _wordlist(tmp_path: Path, lines: list[str]) -> str:
    p = tmp_path / "wl.txt"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(p)


def test_wordlist_file(server: int, tmp_path: Path) -> None:
    wl = _wordlist(tmp_path, ["# commentaire", "admin", "secret", "", "old", "nexistepas"])
    res = asyncio.run(_module(wordlist=wl).run(Target("127.0.0.1", server)))
    assert res.status == Status.SUCCESS
    found = {d["path"]: d["status"] for d in res.data["found"]}
    assert found == {"admin": 200, "secret": 403, "old": 301}
    assert "nexistepas" not in found
    assert res.data["tested"] == 4
    assert res.data["errors"] == 0
    assert res.module == "recon/dir_enum"


def test_default_wordlist(server: int) -> None:
    res = asyncio.run(_module().run(Target("127.0.0.1", server)))
    assert res.status == Status.SUCCESS
    assert res.data["tested"] == 10
    assert {d["path"] for d in res.data["found"]} <= {"admin"}


def test_wordlist_missing(server: int, tmp_path: Path) -> None:
    mod = _module(wordlist=str(tmp_path / "absent.txt"))
    res = asyncio.run(mod.run(Target("127.0.0.1", server)))
    assert res.status == Status.ERROR


def test_unreachable() -> None:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    res = asyncio.run(_module().run(Target("127.0.0.1", port)))
    assert res.status == Status.FAILURE
    assert res.data["errors"] == res.data["tested"]


def test_invalid_status_include(server: int) -> None:
    res = asyncio.run(_module(status_include="abc").run(Target("127.0.0.1", server)))
    assert res.status == Status.ERROR


def test_invalid_scheme(server: int) -> None:
    res = asyncio.run(_module(scheme="ftp").run(Target("127.0.0.1", server)))
    assert res.status == Status.ERROR
