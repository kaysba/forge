"""Tests de forge.core.types."""

from dataclasses import FrozenInstanceError

import pytest

from forge.core.types import Result, Status, Target


def test_target_equal_and_same_hash() -> None:
    a, b = Target("h", 80), Target("h", 80)
    assert a == b
    assert hash(a) == hash(b)


def test_target_set_dedup() -> None:
    assert len({Target("h", 80), Target("h", 80), Target("h", 81)}) == 2


def test_target_as_dict_key() -> None:
    d = {Target("h", 80): 1}
    assert d[Target("h", 80, {"x": 1})] == 1


def test_metadata_ignored_in_eq_and_hash() -> None:
    a, b = Target("h", 80, {"a": 1}), Target("h", 80, {})
    assert a == b
    assert hash(a) == hash(b)


def test_target_frozen() -> None:
    t = Target("h")
    with pytest.raises(FrozenInstanceError):
        t.host = "x"  # type: ignore[misc]


def test_target_defaults() -> None:
    t = Target("h")
    assert t.port is None
    assert t.metadata == {}


@pytest.mark.parametrize("status", list(Status))
def test_result_ok(status: Status) -> None:
    r = Result(Target("h"), status, "m")
    assert r.ok is (status is Status.SUCCESS)


def test_result_timestamp_tz_aware() -> None:
    r = Result(Target("h"), Status.SUCCESS, "m")
    assert r.timestamp.tzinfo is not None


def test_result_defaults() -> None:
    r = Result(Target("h"), Status.SKIPPED, "m")
    assert r.data == {}
    assert r.message == ""


def test_result_defaults_not_shared() -> None:
    a = Result(Target("h"), Status.SUCCESS, "m")
    b = Result(Target("h"), Status.SUCCESS, "m")
    a.data["k"] = 1
    assert b.data == {}
