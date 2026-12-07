"""Orchestrateur : execute un module sur plusieurs cibles en concurrence bornee."""

from __future__ import annotations

import asyncio

from forge.core.module import BaseModule
from forge.core.types import Result, Status, Target


def _module_name(module: BaseModule) -> str:
    """Identite du module : key ("category/name") si dispo, sinon info.name / classe."""
    try:
        return module.key
    except AttributeError:
        return getattr(getattr(module, "info", None), "name", None) or type(module).__name__


class Orchestrator:
    """Lance un module sur N cibles avec au plus `concurrency` runs simultanes."""

    def __init__(self, concurrency: int = 10) -> None:
        if concurrency < 1:
            raise ValueError("concurrency doit etre >= 1")
        self.concurrency = concurrency

    async def run(
        self,
        module: BaseModule,
        targets: list[Target],
        *,
        timeout: float | None = None,
    ) -> list[Result]:
        """Execute module sur chaque cible ; un echec n'affecte pas les autres."""
        if not targets:
            return []
        sem = asyncio.Semaphore(self.concurrency)
        name = _module_name(module)

        async def _one(target: Target) -> Result:
            async with sem:
                try:
                    if timeout is None:
                        return await module.run(target)
                    async with asyncio.timeout(timeout) as scope:
                        return await module.run(target)
                except Exception as exc:
                    if timeout is not None and isinstance(exc, TimeoutError) and scope.expired():
                        return Result(
                            target,
                            Status.ERROR,
                            module=name,
                            message=f"timeout après {timeout}s",
                        )
                    return Result(
                        target,
                        Status.ERROR,
                        module=name,
                        message=f"{type(exc).__name__}: {exc}",
                    )

        return list(await asyncio.gather(*(_one(t) for t in targets)))

    def run_sync(
        self,
        module: BaseModule,
        targets: list[Target],
        *,
        timeout: float | None = None,
    ) -> list[Result]:
        """Version synchrone de run (hors boucle asyncio existante)."""
        return asyncio.run(self.run(module, targets, timeout=timeout))
