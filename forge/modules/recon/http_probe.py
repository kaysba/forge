"""Fingerprint HTTP : une requete ordinaire, remonte statut, serveur, titre, en-tetes.

Les certificats HTTPS sont verifies (contexte ssl par defaut). Les certs
auto-signes de lab echoueront donc en FAILURE ; on ne desactive pas la verif.
"""

from __future__ import annotations

import asyncio
import re
import ssl
import urllib.error
import urllib.request
from typing import Any

from forge.core.module import BaseModule, ModuleInfo, Option
from forge.core.types import Result, Status, Target

USER_AGENT = "forge/0.0.1"
MAX_BODY = 65536
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Ne suit pas les redirections : la reponse 3xx sort en HTTPError."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


class HttpProbeModule(BaseModule):
    info = ModuleInfo(
        name="http_probe",
        category="recon",
        description="Fingerprint HTTP : statut, serveur, titre, en-têtes.",
        authors=["forge"],
    )
    options = [
        Option("scheme", default="http", type=str, description="http ou https"),
        Option("path", default="/", type=str, description="Chemin de la requête"),
        Option("method", default="GET", type=str, description="Méthode HTTP (GET/HEAD)"),
        Option("timeout", default="5.0", type=str, description="Timeout requête (secondes)"),
        Option(
            "follow_redirects",
            default=True,
            type=bool,
            description="Suivre les redirections 3xx",
        ),
    ]

    @staticmethod
    def _parse(body: bytes, method: str) -> str | None:
        if method == "HEAD":
            return None
        m = _TITLE_RE.search(body.decode("utf-8", errors="replace"))
        if not m:
            return None
        return " ".join(m.group(1).split()) or None

    def _fetch(
        self, url: str, method: str, timeout: float, follow_redirects: bool
    ) -> dict[str, Any]:
        req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
        handlers: list[Any] = [urllib.request.HTTPSHandler(context=ssl.create_default_context())]
        if not follow_redirects:
            handlers.append(_NoRedirect())
        opener = urllib.request.build_opener(*handlers)
        try:
            resp = opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            resp = exc
        try:
            body = b"" if method == "HEAD" else resp.read(MAX_BODY)
            headers = {k: v for k, v in resp.headers.items()}
            return {
                "status": resp.status if hasattr(resp, "status") else resp.code,
                "reason": getattr(resp, "reason", "") or "",
                "headers": headers,
                "server": resp.headers.get("Server"),
                "content_type": resp.headers.get("Content-Type"),
                "title": self._parse(body, method),
            }
        finally:
            resp.close()

    async def run(self, target: Target) -> Result:
        def err(msg: str, status: Status = Status.ERROR) -> Result:
            return Result(target=target, status=status, module=self.key, data={}, message=msg)

        scheme = str(self.get("scheme")).lower()
        if scheme not in ("http", "https"):
            return err(f"scheme invalide: {scheme!r} (http ou https)")
        try:
            timeout = float(self.get("timeout"))
        except (TypeError, ValueError):
            return err(f"timeout invalide: {self.get('timeout')!r}")
        if timeout <= 0:
            return err(f"timeout invalide: {timeout}")

        port = target.port if target.port else (443 if scheme == "https" else 80)
        path = str(self.get("path") or "/")
        if not path.startswith("/"):
            path = "/" + path
        method = str(self.get("method")).upper()
        url = f"{scheme}://{target.host}:{port}{path}"

        try:
            info = await asyncio.to_thread(
                self._fetch, url, method, timeout, bool(self.get("follow_redirects"))
            )
        except (urllib.error.URLError, TimeoutError, ssl.SSLError, OSError, ValueError) as exc:
            return err(f"connexion impossible: {exc}", Status.FAILURE)

        code = info["status"]
        server = info["server"]
        title = info["title"]
        return Result(
            target=target,
            status=Status.SUCCESS,
            module=self.key,
            data={
                "url": url,
                "status": code,
                "server": server,
                "title": title,
                "content_type": info["content_type"],
                "headers": info["headers"],
            },
            message=f"HTTP {code} {info['reason']} | {server or '?'} | {title or ''}",
        )
