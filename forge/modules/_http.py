"""Helpers HTTP partagés par les modules (stdlib urllib).

Centralise l'User-Agent et le handler « ne pas suivre les redirections »,
réutilisés par plusieurs modules recon/exploit. Ce n'est pas un module
exécutable : le loader l'importe sans y trouver de BaseModule.
"""

from __future__ import annotations

import urllib.request

USER_AGENT = "forge/0.0.1"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Handler d'opener qui ne suit pas les redirections : un 3xx sort en HTTPError."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


def request(
    url: str,
    *,
    method: str | None = None,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> urllib.request.Request:
    """Construit une Request urllib avec l'User-Agent forge déjà posé."""
    merged = {"User-Agent": USER_AGENT}
    if headers:
        merged.update(headers)
    return urllib.request.Request(url, data=data, method=method, headers=merged)
