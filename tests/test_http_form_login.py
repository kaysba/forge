"""Tests du module exploit/http_form_login contre un faux login HTTP local."""

from __future__ import annotations

import asyncio
import socket
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from forge.core.types import Status, Target
from forge.modules.exploit.http_form_login import HttpFormLoginModule

VALID_USER = "admin"
VALID_PASS = "secret123"


class _LoginHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode()
        fields = dict(urllib.parse.parse_qsl(raw))
        if fields.get("username") == VALID_USER and fields.get("password") == VALID_PASS:
            self.send_response(302)
            self.send_header("Location", "/dashboard")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            body = b"invalid credentials"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _LoginHandler)
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        srv.shutdown()
        thread.join(timeout=2)


def _closed_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _wordlist(tmp_path, names):
    path = tmp_path / "pw.txt"
    path.write_text("\n".join(names) + "\n", encoding="utf-8")
    return str(path)


def _run(port, **opts):
    mod = HttpFormLoginModule()
    mod.set("path", "/login")
    for key, value in opts.items():
        mod.set(key, value)
    return asyncio.run(mod.run(Target("127.0.0.1", port)))


def test_success_via_fail_string(server, tmp_path):
    wl = _wordlist(tmp_path, ["wrong", VALID_PASS, "other"])
    res = _run(server, passwords=wl, fail_string="invalid credentials")
    assert res.status is Status.SUCCESS
    assert {"username": VALID_USER, "password": VALID_PASS} in res.data["found"]
    assert res.module == "exploit/http_form_login"


def test_success_via_redirect(server, tmp_path):
    wl = _wordlist(tmp_path, ["wrong", VALID_PASS, "other"])
    res = _run(server, passwords=wl)  # fail_string vide -> détection 302
    assert res.status is Status.SUCCESS
    assert res.data["found"][0]["password"] == VALID_PASS


def test_no_valid_password(server, tmp_path):
    wl = _wordlist(tmp_path, ["wrong", "other"])
    res = _run(server, passwords=wl, fail_string="invalid credentials")
    assert res.status is Status.FAILURE
    assert res.data["found"] == []
    assert res.data["tried"] == 2


def test_stop_on_success_short_circuits(server, tmp_path):
    wl = _wordlist(tmp_path, ["wrong", VALID_PASS, "other"])
    res = _run(server, passwords=wl, concurrency=1, stop_on_success="true")
    assert res.status is Status.SUCCESS
    assert len(res.data["found"]) == 1
    assert res.data["tried"] == 2  # s'arrête avant d'essayer "other"


def test_no_stop_tries_all(server, tmp_path):
    wl = _wordlist(tmp_path, ["wrong", VALID_PASS, "other"])
    res = _run(server, passwords=wl, concurrency=1, stop_on_success="false")
    assert res.status is Status.SUCCESS
    assert res.data["tried"] == 3


def test_missing_wordlist(server):
    res = _run(server, passwords="/nexiste/pas/pw.txt")
    assert res.status is Status.ERROR


def test_unreachable_target(tmp_path):
    wl = _wordlist(tmp_path, ["wrong", VALID_PASS])
    res = _run(_closed_port(), passwords=wl, timeout="1")
    assert res.status is Status.ERROR


def test_invalid_timeout(server, tmp_path):
    wl = _wordlist(tmp_path, [VALID_PASS])
    res = _run(server, passwords=wl, timeout="xx")
    assert res.status is Status.ERROR


def test_invalid_scheme(server, tmp_path):
    wl = _wordlist(tmp_path, [VALID_PASS])
    res = _run(server, passwords=wl, scheme="ftp")
    assert res.status is Status.ERROR
