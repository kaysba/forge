"""Tests du ModuleLoader sur des packages factices crees dans tmp_path."""

from __future__ import annotations

import sys
import textwrap
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from forge.core.loader import ModuleLoader
from forge.core.module import BaseModule

HEADER = """
from forge.core.module import BaseModule, ModuleInfo
from forge.core.types import Result


"""


def _concrete(cls_name: str, category: str, name: str) -> str:
    return textwrap.dedent(
        f"""
        class {cls_name}(BaseModule):
            info = ModuleInfo(name="{name}", category="{category}")

            async def run(self, target):
                raise NotImplementedError
        """
    )


PackageFactory = Callable[[str, dict[str, str]], str]


@pytest.fixture
def make_package(tmp_path: Path) -> Iterator[PackageFactory]:
    created: list[str] = []
    sys.path.insert(0, str(tmp_path))

    def factory(name: str, files: dict[str, str]) -> str:
        pkg = tmp_path / name
        pkg.mkdir()
        (pkg / "__init__.py").write_text("")
        for fname, body in files.items():
            (pkg / fname).write_text(HEADER + body)
        created.append(name)
        return name

    yield factory

    sys.path.remove(str(tmp_path))
    for mod in list(sys.modules):
        if any(mod == n or mod.startswith(n + ".") for n in created):
            del sys.modules[mod]


@pytest.fixture
def loader(make_package: PackageFactory) -> ModuleLoader:
    abstract = textwrap.dedent(
        """
        class Abstract(BaseModule):
            info = ModuleInfo(name="abs", category="recon")
        """
    )
    pkg = make_package(
        "fake_ok",
        {
            "a.py": _concrete("ModA", "recon", "alpha"),
            "b.py": _concrete("ModB", "exploit", "beta") + abstract,
        },
    )
    ld = ModuleLoader(package=pkg)
    ld.load()
    return ld


def test_load_discovers_exactly_concrete_modules(loader: ModuleLoader) -> None:
    assert loader.keys() == ["exploit/beta", "recon/alpha"]
    assert set(loader.registry) == {"recon/alpha", "exploit/beta"}


def test_abstract_and_base_excluded(loader: ModuleLoader) -> None:
    assert BaseModule not in loader.registry.values()
    assert "recon/abs" not in loader.registry
    assert all(cls.__name__ != "Abstract" for cls in loader.registry.values())


def test_get_and_create(loader: ModuleLoader) -> None:
    cls = loader.get("recon/alpha")
    assert cls.__name__ == "ModA"
    assert isinstance(loader.create("exploit/beta"), BaseModule)


def test_get_missing_key_raises(loader: ModuleLoader) -> None:
    with pytest.raises(KeyError):
        loader.get("recon/nope")


def test_load_is_idempotent(loader: ModuleLoader) -> None:
    first = dict(loader.registry)
    assert loader.load() == first
    assert loader.errors == []


def test_key_collision_raises(make_package: PackageFactory) -> None:
    pkg = make_package(
        "fake_dup",
        {
            "a.py": _concrete("ModA", "recon", "same"),
            "b.py": _concrete("ModB", "recon", "same"),
        },
    )
    with pytest.raises(ValueError, match="recon/same"):
        ModuleLoader(package=pkg).load()


def test_import_error_is_captured(make_package: PackageFactory) -> None:
    pkg = make_package(
        "fake_err",
        {
            "good.py": _concrete("Good", "post", "ok"),
            "bad.py": "raise RuntimeError('boom')\n",
        },
    )
    ld = ModuleLoader(package=pkg)
    registry = ld.load()
    assert list(registry) == ["post/ok"]
    assert len(ld.errors) == 1
    name, exc = ld.errors[0]
    assert name == f"{pkg}.bad"
    assert isinstance(exc, RuntimeError)


def test_broken_subpackage_recorded_once(make_package: PackageFactory) -> None:
    pkg = make_package("fake_suberr", {"good.py": _concrete("Good", "post", "ok")})
    sub = Path(sys.path[0]) / pkg / "sub"
    sub.mkdir()
    (sub / "__init__.py").write_text("raise RuntimeError('boom')\n")
    ld = ModuleLoader(package=pkg)
    ld.load()
    names = [n for n, _ in ld.errors]
    assert names.count(f"{pkg}.sub") == 1


def test_concrete_without_info_reported(make_package: PackageFactory) -> None:
    body = textwrap.dedent(
        """
        class NoInfo(BaseModule):
            async def run(self, target):
                raise NotImplementedError
        """
    )
    pkg = make_package("fake_noinfo", {"n.py": body})
    ld = ModuleLoader(package=pkg)
    registry = ld.load()
    assert registry == {}
    assert len(ld.errors) == 1
    name, exc = ld.errors[0]
    assert name == f"{pkg}.n.NoInfo"
    assert isinstance(exc, ValueError)
