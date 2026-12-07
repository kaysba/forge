"""Decouverte dynamique des modules sous forge.modules."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
import sys
from types import ModuleType

from forge.core.module import BaseModule


class ModuleLoader:
    """Indexe les sous-classes concretes de BaseModule par "category/name"."""

    def __init__(self, package: str = "forge.modules") -> None:
        self.package = package
        self.registry: dict[str, type[BaseModule]] = {}
        self.errors: list[tuple[str, Exception]] = []

    def load(self) -> dict[str, type[BaseModule]]:
        """Importe le package, parcourt ses sous-modules et remplit le registry.

        Leve ValueError en cas de collision de cle. Les erreurs d'import de
        sous-modules sont consignees dans self.errors.
        """
        self.registry = {}
        self.errors = []
        root = importlib.import_module(self.package)
        path = getattr(root, "__path__", None)
        if path is None:
            return self.registry

        def on_error(name: str) -> None:
            # walk_packages appelle onerror dans un except : sys.exception() est l'erreur.
            exc = sys.exception()
            if isinstance(exc, Exception):
                self._add_error(name, exc)

        for info in pkgutil.walk_packages(path, prefix=f"{self.package}.", onerror=on_error):
            try:
                module = importlib.import_module(info.name)
            except Exception as exc:  # noqa: BLE001 - robustesse voulue
                self._add_error(info.name, exc)
                continue
            self._collect(module)
        return self.registry

    def _add_error(self, name: str, exc: Exception) -> None:
        """Consigne une erreur sauf si ce nom y figure deja."""
        if all(existing != name for existing, _ in self.errors):
            self.errors.append((name, exc))

    def _collect(self, module: ModuleType) -> None:
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ != module.__name__:
                continue
            if not issubclass(cls, BaseModule) or cls is BaseModule:
                continue
            if inspect.isabstract(cls):
                continue
            info = getattr(cls, "info", None)
            if info is None:
                self._add_error(
                    f"{cls.__module__}.{cls.__qualname__}", ValueError("info manquant")
                )
                continue
            key = f"{info.category}/{info.name}"
            existing = self.registry.get(key)
            if existing is not None and existing is not cls:
                raise ValueError(
                    f"collision de cle {key!r} : "
                    f"{existing.__module__}.{existing.__qualname__} et "
                    f"{cls.__module__}.{cls.__qualname__}"
                )
            self.registry[key] = cls

    def keys(self) -> list[str]:
        """Cles triees."""
        return sorted(self.registry)

    def get(self, key: str) -> type[BaseModule]:
        """Classe associee a key ; KeyError si absente."""
        try:
            return self.registry[key]
        except KeyError:
            raise KeyError(f"module inconnu : {key!r}") from None

    def create(self, key: str) -> BaseModule:
        """Instancie le module associe a key."""
        return self.get(key)()
