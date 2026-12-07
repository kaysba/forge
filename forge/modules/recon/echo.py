"""Module de demo : renvoie la cible et une note (aucun acces reseau)."""

from __future__ import annotations

import asyncio

from forge.core.module import BaseModule, ModuleInfo, Option
from forge.core.types import Result, Status, Target


class EchoModule(BaseModule):
    info = ModuleInfo(
        name="echo",
        category="recon",
        description="Module de démo : renvoie la cible et une note.",
        authors=["forge"],
    )
    options = [
        Option(
            name="note",
            required=False,
            default="hello",
            type=str,
            description="Texte renvoyé dans le résultat",
        )
    ]

    async def run(self, target: Target) -> Result:
        await asyncio.sleep(0)
        return Result(
            target=target,
            status=Status.SUCCESS,
            module=self.key,
            data={"host": target.host, "port": target.port},
            message=self.get("note"),
        )
