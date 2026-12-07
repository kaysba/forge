"""Etat de session : module courant, cibles, validation avant run."""

from __future__ import annotations

import re

from forge.core.loader import ModuleLoader
from forge.core.module import BaseModule
from forge.core.types import Target

_TARGET_KEYS = {"target", "targets", "rhost", "rhosts"}


def parse_target(token: str) -> Target:
    """Parse "host" ou "host:port" en Target ; ValueError si mal forme."""
    token = token.strip()
    if not token:
        raise ValueError("cible vide")
    host, sep, port_text = token.partition(":")
    if not host:
        raise ValueError(f"cible mal formee : {token!r}")
    if not sep:
        return Target(host=host)
    if ":" in port_text:
        raise ValueError(f"cible mal formee : {token!r}")
    try:
        port = int(port_text)
    except ValueError:
        raise ValueError(f"port invalide dans {token!r}") from None
    return Target(host=host, port=port)


class Session:
    """Porteur d'etat : module selectionne et cibles ; sans orchestrateur."""

    def __init__(self, loader: ModuleLoader | None = None) -> None:
        if loader is None:
            loader = ModuleLoader()
            loader.load()
        self.loader = loader
        self.current: BaseModule | None = None
        self.current_key: str | None = None
        self.targets: list[Target] = []

    def available(self) -> list[str]:
        """Cles des modules disponibles."""
        return self.loader.keys()

    def use(self, key: str) -> None:
        """Selectionne un module neuf ; KeyError si cle inconnue."""
        module = self.loader.create(key)
        self.current = module
        self.current_key = key

    def set(self, name: str, value: str) -> None:
        """Positionne les cibles ou une option du module courant."""
        if name.lower() in _TARGET_KEYS:
            tokens = [t for t in re.split(r"[,\s]+", value) if t]
            if not tokens:
                raise ValueError("aucune cible valide")
            self.targets = [parse_target(t) for t in tokens]
            return
        if self.current is None:
            raise RuntimeError("aucun module sélectionné")
        self.current.set(name, value)

    def unset(self, name: str) -> None:
        """Vide les cibles ou remet une option du module courant a son defaut."""
        if name.lower() in _TARGET_KEYS:
            self.targets = []
            return
        if self.current is None:
            raise RuntimeError("aucun module sélectionné")
        self.current.reset(name)

    def back(self) -> None:
        """Deselectionne le module ; les cibles sont conservees."""
        self.current = None
        self.current_key = None

    def prepare(self) -> tuple[BaseModule, list[Target]]:
        """Valide l'etat et renvoie (module, cibles) prets pour run."""
        if self.current is None:
            raise RuntimeError("aucun module sélectionné")
        self.current.validate()
        if not self.targets:
            raise RuntimeError("aucune cible définie")
        return self.current, list(self.targets)
