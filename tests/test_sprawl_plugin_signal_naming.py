"""A signal name is explicit and namespaced. This check does not subscribe."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_signal_naming import (
    ObservationError,
    check_plugin_signal_naming,
)


_EXAMPLES = (
    "room.on_join_request",
    "room.on_message",
    "room.on_policy_change",
    "object.on_state_change",
    "object.on_position_change",
)


def _expect(code: str, **overrides: object) -> None:
    payload = {"signal": "room.on_join_request"}
    payload.update(overrides)
    with pytest.raises(ObservationError) as caught:
        check_plugin_signal_naming(**payload)
    assert caught.value.code == code


def _observation(**overrides: object) -> dict[str, object]:
    result = {
        "kind": "plugin_signal_naming",
        "readable": True,
        "stored": False,
        "joins": False,
        "subscribed": False,
        "explicit": True,
        "namespaced": True,
        "signal": "room.on_join_request",
        "example": True,
        "examples": _EXAMPLES,
        "examples_complete": False,
        "catalog": "SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md",
        "catalog_here": False,
        "model": "subscription",
        "universe": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    result.update(overrides)
    return result


@pytest.mark.parametrize("signal", _EXAMPLES)
def test_examples_are_namespaced_and_not_the_catalog(signal: str) -> None:
    result = check_plugin_signal_naming(signal=signal)
    assert result == _observation(signal=signal, example=True)


@pytest.mark.parametrize(
    "signal",
    (
        "room.on_join",
        "permission.on_revoked",
        "plugin.on_disable",
        "resident.wake",
        "shard.on_open",
    ),
)
def test_another_namespaced_name_is_not_an_example(signal: str) -> None:
    result = check_plugin_signal_naming(signal=signal)
    assert result == _observation(signal=signal, example=False)
    assert signal not in result["examples"]


def test_explicit_false_flags_leave_the_name() -> None:
    result = check_plugin_signal_naming(
        signal="object.on_state_change",
        owns_catalog=False,
        examples_are_catalog=False,
        defines_universe=False,
        denies_model=False,
        adds_name=False,
        subscribes=False,
        freezes=False,
        joins=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    assert result == _observation(signal="object.on_state_change")


@pytest.mark.parametrize(
    "signal",
    ("", " ", "room.on join", " room.on_join", "room.on_join ", "Room.on_join", "room.on-join", "room.on_Join", None, 1, b"room.on_join"),
)
def test_not_explicit(signal: object) -> None:
    _expect("not_explicit", signal=signal)


@pytest.mark.parametrize(
    "signal",
    ("join", "room.on.join", ".on_join", "room.", "room.on_join.extra", "."),
)
def test_not_namespaced(signal: str) -> None:
    _expect("not_namespaced", signal=signal)


def test_catalog_stays_in_the_other_document() -> None:
    _expect("catalog_elsewhere", owns_catalog=True)


def test_examples_are_not_the_catalog() -> None:
    _expect("examples_are_not_catalog", examples_are_catalog=True)


def test_this_document_is_not_the_universe() -> None:
    _expect("not_the_universe", signal="shard.on_open", defines_universe=True)


def test_this_document_is_the_subscription_model() -> None:
    _expect("subscription_model", denies_model=True)


def test_a_name_is_not_added() -> None:
    _expect("does_not_add", signal="shard.on_open", adds_name=True)


def test_does_not_subscribe() -> None:
    _expect("does_not_subscribe", subscribes=True)


def test_does_not_freeze() -> None:
    _expect("does_not_freeze", freezes=True)


def test_does_not_join() -> None:
    _expect("does_not_join", joins=True)


def test_holds_sol() -> None:
    _expect("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _expect("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _expect("routes_sol", routes_sol=True)


@pytest.mark.parametrize(
    "field",
    (
        "owns_catalog",
        "examples_are_catalog",
        "defines_universe",
        "denies_model",
        "adds_name",
        "subscribes",
        "freezes",
        "joins",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ),
)
@pytest.mark.parametrize("value", (1, "yes", None))
def test_dishonest_claim(field: str, value: object) -> None:
    _expect(field, **{field: value})


def test_shape_before_a_claim() -> None:
    _expect("not_explicit", signal="", owns_catalog=True)
    _expect("not_namespaced", signal="join", defines_universe=True)


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        check_plugin_signal_naming("room.on_join_request")
