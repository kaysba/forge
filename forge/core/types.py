"""Types de base partages par le core : Status, Target, Result."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any


class Status(Enum):
    """Etat final d'une execution de module."""

    SUCCESS = "success"
    FAILURE = "failure"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class Target:
    """Cible immuable et hashable. metadata est exclu de eq/hash."""

    host: str
    port: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict, compare=False)


@dataclass(slots=True)
class Result:
    """Resultat produit par un module pour une cible."""

    target: Target
    status: Status
    module: str
    data: dict[str, Any] = field(default_factory=dict)
    message: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def ok(self) -> bool:
        """True si le statut est SUCCESS."""
        return self.status is Status.SUCCESS
