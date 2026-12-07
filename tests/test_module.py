"""Tests de forge.core.module."""

from __future__ import annotations

import asyncio

import pytest

from forge.core.module import BaseModule, ModuleInfo, Option
from forge.core.types import Result, Status, Target


class DummyModule(BaseModule):
    info = ModuleInfo(name="dummy", category="recon", description="test")
    options = [
        Option("host", required=True, description="hote"),
        Option("port", default=80, type=int, description="port"),
        Option("verbose", default=False, type=bool),
        Option("label", default="x"),
    ]

    async def run(self, target: Target) -> Result:
        return Result(target=target, status=Status.SUCCESS, module=self.info.name)


def test_defaults_and_get() -> None:
    m = DummyModule()
    assert m.get("host") is None
    assert m.get("port") == 80
    assert m.get("verbose") is False
    assert m.get("label") == "x"
    with pytest.raises(KeyError):
        m.get("nope")


def test_set_casts() -> None:
    m = DummyModule()
    m.set("port", "8080")
    m.set("verbose", "TRUE")
    m.set("label", 5)
    assert m.get("port") == 8080 and isinstance(m.get("port"), int)
    assert m.get("verbose") is True
    assert m.get("label") == "5"
    m.set("port", 22)
    assert m.get("port") == 22
    m.set("verbose", "off")
    assert m.get("verbose") is False


def test_set_invalid_values() -> None:
    m = DummyModule()
    with pytest.raises(ValueError):
        m.set("verbose", "maybe")
    with pytest.raises(ValueError):
        m.set("port", "abc")


def test_set_unknown_option() -> None:
    with pytest.raises(KeyError):
        DummyModule().set("nope", 1)


def test_missing_required_and_validate() -> None:
    m = DummyModule()
    assert m.missing_required() == ["host"]
    with pytest.raises(ValueError, match="host"):
        m.validate()
    m.set("host", "10.0.0.1")
    assert m.missing_required() == []
    m.validate()


def test_options_view() -> None:
    m = DummyModule()
    m.set("host", "h")
    assert m.options_view() == [
        ("host", "h", True, "hote"),
        ("port", 80, False, "port"),
        ("verbose", False, False, ""),
        ("label", "x", False, ""),
    ]


def test_run() -> None:
    target = Target("10.0.0.1", 80)
    result = asyncio.run(DummyModule().run(target))
    assert result.status is Status.SUCCESS
    assert result.module == "dummy"
    assert result.target == target


def test_base_module_is_abstract() -> None:
    with pytest.raises(TypeError):
        BaseModule()  # type: ignore[abstract]


def test_key() -> None:
    assert DummyModule().key == "recon/dummy"
