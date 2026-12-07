"""Contrat des modules : Option, ModuleInfo, BaseModule."""

from __future__ import annotations

import copy
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar

from forge.core.types import Result, Target

_TRUE = {"true", "1", "yes", "on"}
_FALSE = {"false", "0", "no", "off"}


@dataclass
class Option:
    """Descripteur d'une option reglable."""

    name: str
    required: bool = False
    default: Any = None
    description: str = ""
    type: type = str

    def cast(self, value: Any) -> Any:
        """Convertit value vers self.type ; ValueError si impossible."""
        if self.type is bool:
            if isinstance(value, bool):
                return value
            text = str(value).strip().lower()
            if text in _TRUE:
                return True
            if text in _FALSE:
                return False
            raise ValueError(f"option '{self.name}': booleen invalide {value!r}")
        if self.type is int:
            if isinstance(value, int) and not isinstance(value, bool):
                return value
            try:
                return int(value)
            except (TypeError, ValueError):
                raise ValueError(
                    f"option '{self.name}': entier invalide {value!r}"
                ) from None
        if isinstance(value, self.type):
            return value
        return self.type(value)


@dataclass(frozen=True)
class ModuleInfo:
    """Metadonnees d'un module (category : recon, exploit ou post)."""

    name: str
    category: str
    description: str = ""
    authors: list[str] = field(default_factory=list)


class BaseModule(ABC):
    """Classe de base des modules ; les sous-classes definissent info et options."""

    info: ClassVar[ModuleInfo]
    options: ClassVar[list[Option]] = []

    def __init__(self) -> None:
        self._values: dict[str, Any] = {
            o.name: copy.deepcopy(o.default) for o in self.options
        }

    @property
    def key(self) -> str:
        """Cle du module : "category/name"."""
        return f"{self.info.category}/{self.info.name}"

    def _option(self, name: str) -> Option:
        for opt in self.options:
            if opt.name == name:
                return opt
        raise KeyError(f"option inconnue : {name!r}")

    def set(self, name: str, value: Any) -> None:
        """Positionne une option apres cast vers son type."""
        self._values[name] = self._option(name).cast(value)

    def reset(self, name: str) -> None:
        """Remet l'option name a son defaut ; KeyError si inconnue."""
        self._values[name] = copy.deepcopy(self._option(name).default)

    def get(self, name: str) -> Any:
        """Renvoie la valeur courante d'une option."""
        return self._values[name]

    def options_view(self) -> list[tuple[str, Any, bool, str]]:
        """Liste (nom, valeur, required, description) pour `show options`."""
        return [
            (o.name, self._values[o.name], o.required, o.description)
            for o in self.options
        ]

    def missing_required(self) -> list[str]:
        """Noms des options required encore a None."""
        return [
            o.name for o in self.options if o.required and self._values[o.name] is None
        ]

    def validate(self) -> None:
        """Leve ValueError si des options required manquent."""
        missing = self.missing_required()
        if missing:
            raise ValueError(f"options requises manquantes : {', '.join(missing)}")

    @abstractmethod
    async def run(self, target: Target) -> Result:
        """Execute le module sur une cible fournie par l'orchestrateur."""
