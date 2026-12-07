"""Tests de Session avec un loader factice."""

from __future__ import annotations

from typing import cast

import pytest

from forge.core.loader import ModuleLoader
from forge.core.module import BaseModule, ModuleInfo, Option
from forge.core.session import Session, parse_target
from forge.core.types import Result, Target


class DummyModule(BaseModule):
    info = ModuleInfo(name="dummy", category="recon")
    options = [
        Option("need", required=True, description="requis"),
        Option("port", default=80, type=int),
    ]

    async def run(self, target: Target) -> Result:
        raise NotImplementedError


class FakeLoader:
    def keys(self) -> list[str]:
        return ["recon/dummy"]

    def get(self, key: str) -> type[BaseModule]:
        if key != "recon/dummy":
            raise KeyError(key)
        return DummyModule

    def create(self, key: str) -> BaseModule:
        return self.get(key)()


@pytest.fixture
def session() -> Session:
    return Session(cast(ModuleLoader, FakeLoader()))


def test_parse_target_ok() -> None:
    assert parse_target("h") == Target("h", None)
    assert parse_target("h:22") == Target("h", 22)


@pytest.mark.parametrize("bad", ["", "  ", "h:bad", ":22", "h:1:2"])
def test_parse_target_invalid(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_target(bad)


def test_available(session: Session) -> None:
    assert session.available() == ["recon/dummy"]


def test_use(session: Session) -> None:
    session.use("recon/dummy")
    assert isinstance(session.current, DummyModule)
    assert session.current_key == "recon/dummy"


def test_use_replaces_with_fresh_instance(session: Session) -> None:
    session.use("recon/dummy")
    first = session.current
    session.use("recon/dummy")
    assert session.current is not first


def test_use_unknown(session: Session) -> None:
    with pytest.raises(KeyError):
        session.use("nope")
    assert session.current is None


def test_set_targets(session: Session) -> None:
    session.set("target", "a,b:80")
    assert session.targets == [Target("a", None), Target("b", 80)]
    session.set("RHOSTS", "c d:1")
    assert session.targets == [Target("c", None), Target("d", 1)]


@pytest.mark.parametrize("value", ["", " , ", "a:bad"])
def test_set_targets_invalid(session: Session, value: str) -> None:
    session.set("target", "keep")
    with pytest.raises(ValueError):
        session.set("target", value)
    assert session.targets == [Target("keep")]


def test_set_option_without_module(session: Session) -> None:
    with pytest.raises(RuntimeError):
        session.set("need", "x")


def test_set_option_delegates(session: Session) -> None:
    session.use("recon/dummy")
    session.set("need", "x")
    session.set("port", "8080")
    assert session.current is not None
    assert session.current.get("need") == "x"
    assert session.current.get("port") == 8080


def test_set_unknown_option(session: Session) -> None:
    session.use("recon/dummy")
    with pytest.raises(KeyError):
        session.set("zzz", "1")


def test_back_keeps_targets(session: Session) -> None:
    session.use("recon/dummy")
    session.set("target", "a")
    session.back()
    assert session.current is None
    assert session.current_key is None
    assert session.targets == [Target("a")]


def test_prepare_no_module(session: Session) -> None:
    with pytest.raises(RuntimeError):
        session.prepare()


def test_prepare_missing_option(session: Session) -> None:
    session.use("recon/dummy")
    session.set("target", "a")
    with pytest.raises(ValueError):
        session.prepare()


def test_prepare_no_target(session: Session) -> None:
    session.use("recon/dummy")
    session.set("need", "x")
    with pytest.raises(RuntimeError):
        session.prepare()


def test_prepare_ok(session: Session) -> None:
    session.use("recon/dummy")
    session.set("need", "x")
    session.set("target", "a,b:2")
    module, targets = session.prepare()
    assert module is session.current
    assert targets == [Target("a"), Target("b", 2)]
    assert targets is not session.targets
