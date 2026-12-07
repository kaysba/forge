"""Tests de l'orchestrateur (sans pytest-asyncio)."""

from __future__ import annotations

import asyncio
from typing import ClassVar

import pytest

from forge.core.module import BaseModule, ModuleInfo
from forge.core.orchestrator import Orchestrator
from forge.core.types import Result, Status, Target


class OkModule(BaseModule):
    info: ClassVar[ModuleInfo] = ModuleInfo(name="ok", category="recon")

    async def run(self, target: Target) -> Result:
        return Result(target, Status.SUCCESS, self.info.name, data={"host": target.host})


class BoomModule(BaseModule):
    info: ClassVar[ModuleInfo] = ModuleInfo(name="boom", category="recon")

    async def run(self, target: Target) -> Result:
        raise RuntimeError("boom")


class SelfTimeoutModule(BaseModule):
    info: ClassVar[ModuleInfo] = ModuleInfo(name="selft", category="recon")

    async def run(self, target: Target) -> Result:
        raise TimeoutError("interne")


class MixedModule(BaseModule):
    info: ClassVar[ModuleInfo] = ModuleInfo(name="mixed", category="recon")

    async def run(self, target: Target) -> Result:
        if target.host.startswith("bad"):
            raise RuntimeError("boom")
        return Result(target, Status.SUCCESS, self.info.name)


class SlowModule(BaseModule):
    info: ClassVar[ModuleInfo] = ModuleInfo(name="slow", category="recon")

    def __init__(self, delay: float = 0.05) -> None:
        super().__init__()
        self.delay = delay
        self.current = 0
        self.max_seen = 0

    async def run(self, target: Target) -> Result:
        self.current += 1
        self.max_seen = max(self.max_seen, self.current)
        try:
            await asyncio.sleep(self.delay)
        finally:
            self.current -= 1
        return Result(target, Status.SUCCESS, self.info.name)


def _targets(n: int, prefix: str = "h") -> list[Target]:
    return [Target(f"{prefix}{i}") for i in range(n)]


def test_ok_order_preserved() -> None:
    targets = _targets(8)
    results = asyncio.run(Orchestrator().run(OkModule(), targets))
    assert len(results) == 8
    for t, r in zip(targets, results, strict=True):
        assert r.target == t
        assert r.status is Status.SUCCESS
        assert r.data == {"host": t.host}


def test_exceptions_become_error_results() -> None:
    results = asyncio.run(Orchestrator().run(BoomModule(), _targets(3)))
    assert len(results) == 3
    for r in results:
        assert r.status is Status.ERROR
        assert r.module == "recon/boom"
        assert "RuntimeError" in r.message
        assert "boom" in r.message


def test_errors_isolated_per_target() -> None:
    targets = [Target("ok1"), Target("bad1"), Target("ok2"), Target("bad2")]
    results = asyncio.run(Orchestrator().run(MixedModule(), targets))
    assert [r.status for r in results] == [
        Status.SUCCESS,
        Status.ERROR,
        Status.SUCCESS,
        Status.ERROR,
    ]
    assert [r.target for r in results] == targets


def test_timeout() -> None:
    results = asyncio.run(
        Orchestrator().run(SlowModule(delay=5), _targets(3), timeout=0.05)
    )
    assert len(results) == 3
    for r in results:
        assert r.status is Status.ERROR
        assert "timeout" in r.message


def test_concurrency_bounded() -> None:
    mod = SlowModule(delay=0.05)
    results = asyncio.run(Orchestrator(concurrency=2).run(mod, _targets(5)))
    assert len(results) == 5
    assert all(r.ok for r in results)
    assert 1 <= mod.max_seen <= 2


def test_empty_targets() -> None:
    assert asyncio.run(Orchestrator().run(OkModule(), [])) == []


def test_invalid_concurrency() -> None:
    with pytest.raises(ValueError):
        Orchestrator(concurrency=0)


def test_run_sync_matches_run() -> None:
    targets = _targets(4)
    orch = Orchestrator()
    a = asyncio.run(orch.run(OkModule(), targets))
    b = orch.run_sync(OkModule(), targets)
    assert [(r.target, r.status, r.module, r.data) for r in a] == [
        (r.target, r.status, r.module, r.data) for r in b
    ]


def test_module_timeout_error_without_timeout() -> None:
    results = asyncio.run(Orchestrator().run(SelfTimeoutModule(), _targets(2)))
    for r in results:
        assert r.status is Status.ERROR
        assert "TimeoutError" in r.message
        assert "timeout après None" not in r.message


def test_module_timeout_error_with_timeout_not_expired() -> None:
    results = asyncio.run(
        Orchestrator().run(SelfTimeoutModule(), _targets(2), timeout=5)
    )
    for r in results:
        assert "TimeoutError" in r.message
        assert "timeout après" not in r.message
