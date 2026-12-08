"""Enumeration de chemins web via wordlist (lab/CTF).

Requetes HTTP ordinaires ; les redirections ne sont pas suivies (un 3xx est un signal).
"""

from __future__ import annotations

import asyncio
import urllib.error
import urllib.request
from typing import Any

from forge.core.module import BaseModule, ModuleInfo, Option
from forge.core.types import Result, Status, Target

USER_AGENT = "forge/0.0.1"
DEFAULT_PATHS = [
    "admin",
    "login",
    "robots.txt",
    "dashboard",
    ".git/config",
    "backup",
    "config.php",
    "api",
    "uploads",
    "test",
]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Ne suit pas les redirections : la reponse 3xx sort en HTTPError."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


class DirEnumModule(BaseModule):
    info = ModuleInfo(
        name="dir_enum",
        category="recon",
        description="Énumération de chemins web via wordlist.",
        authors=["forge"],
    )
    options = [
        Option("scheme", default="http", type=str, description="http ou https"),
        Option(
            "wordlist",
            default="",
            type=str,
            description="Fichier wordlist (1 chemin/ligne). Vide = liste intégrée.",
        ),
        Option(
            "status_include",
            default="200,204,301,302,307,401,403",
            type=str,
            description="Statuts considérés comme trouvés (séparés par virgule)",
        ),
        Option("timeout", default="5.0", type=str, description="Timeout par requête (secondes)"),
        Option(
            "concurrency",
            default=20,
            type=int,
            description="Requêtes simultanées max par cible",
        ),
    ]

    @staticmethod
    def _fetch(url: str, timeout: float) -> int | None:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        opener = urllib.request.build_opener(_NoRedirect())
        try:
            resp = opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            return code
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            return None
        try:
            return int(resp.status)
        finally:
            resp.close()

    async def run(self, target: Target) -> Result:
        def err(msg: str) -> Result:
            return Result(
                target=target, status=Status.ERROR, module=self.key, data={}, message=msg
            )

        scheme = str(self.get("scheme")).lower()
        if scheme not in ("http", "https"):
            return err(f"scheme invalide: {scheme!r} (http ou https)")
        port = target.port if target.port else (443 if scheme == "https" else 80)
        base = f"{scheme}://{target.host}:{port}"

        try:
            timeout = float(self.get("timeout"))
        except (TypeError, ValueError):
            return err(f"timeout invalide: {self.get('timeout')!r}")
        if timeout <= 0:
            return err(f"timeout invalide: {timeout}")

        try:
            status_include = {
                int(s) for s in str(self.get("status_include")).split(",") if s.strip()
            }
        except ValueError:
            return err(f"status_include invalide: {self.get('status_include')!r}")
        if not status_include:
            return err("status_include vide")

        try:
            concurrency = max(1, int(self.get("concurrency")))
        except (TypeError, ValueError):
            return err(f"concurrency invalide: {self.get('concurrency')!r}")

        wordlist = str(self.get("wordlist") or "").strip()
        if wordlist:
            try:
                with open(wordlist, encoding="utf-8") as fh:
                    lines = [ln.strip() for ln in fh]
            except (OSError, UnicodeDecodeError) as exc:
                return err(f"wordlist illisible: {wordlist!r} ({exc})")
            paths = [ln for ln in lines if ln and not ln.startswith("#")]
        else:
            paths = list(DEFAULT_PATHS)

        sem = asyncio.Semaphore(concurrency)

        async def probe(path: str) -> tuple[str, int | None]:
            url = base + "/" + path.lstrip("/")
            async with sem:
                code = await asyncio.to_thread(self._fetch, url, timeout)
            return path, code

        results = await asyncio.gather(*(probe(p) for p in paths))

        found: list[dict[str, Any]] = sorted(
            ({"path": p, "status": c} for p, c in results if c is not None and c in status_include),
            key=lambda d: d["path"],
        )
        errors = sum(1 for _, c in results if c is None)

        data = {"base": base, "tested": len(paths), "found": found, "errors": errors}
        if paths and errors == len(paths):
            return Result(
                target=target,
                status=Status.FAILURE,
                module=self.key,
                data=data,
                message="cible injoignable",
            )
        return Result(
            target=target,
            status=Status.SUCCESS,
            module=self.key,
            data=data,
            message=f"{len(found)} trouvé(s) sur {len(paths)} testés",
        )
