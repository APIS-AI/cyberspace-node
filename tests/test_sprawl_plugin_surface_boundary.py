"""Section 14 is the contract. An unlisted section 7 example is not implemented."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_plugin_surface_boundary import (
    ObservationError,
    check_plugin_surface_boundary,
)


_UNLISTED = (
    "room.on_message",
    "room.on_policy_change",
    "object.on_state_change",
    "object.on_position_change",
)

_ROWS = (
    ("host.get_context", True, True, False, False),
    ("host.get_permissions", True, True, False, False),
    ("signal.subscribe", True, True, False, False),
    ("signal.unsubscribe", True, True, False, False),
    ("action.execute", True, True, False, False),
    ("plugin.call", True, True, False, False),
    ("event.ack", True, True, False, False),
    ("host.ready", True, True, False, False),
    ("host.delegate", True, True, False, False),
    ("plugin.dispatch", True, True, False, False),
    ("resident.wake", True, True, False, False),
    ("status.set", True, True, False, False),
    ("status.read", True, True, False, False),
    ("user.datastream.request", True, True, False, False),
    ("user.datastream.list", True, True, False, False),
    ("user.datastream.revoke", True, True, False, False),
    ("global.message.send", True, True, False, False),
    ("global.message.list", True, True, False, False),
    ("network.fetch", True, True, False, False),
    ("files.read", True, True, False, False),
    ("files.write", True, True, False, False),
    ("files.list", True, True, False, False),
    ("artifacts.list", True, True, False, False),
    ("sound.publish", True, True, False, False),
    ("room.on_join_request", True, True, True, False),
    ("room.allow_join", True, True, True, False),
    ("room.deny_join", True, True, True, False),
    ("inspect.get", True, False, True, True),
    ("room.on_message", False, False, True, True),
    ("room.on_policy_change", False, False, True, True),
    ("object.on_state_change", False, False, True, True),
    ("object.on_position_change", False, False, True, True),
)


def _expect(code: str, **overrides: object) -> None:
    payload: dict[str, object] = {"name": "host.get_context"}
    payload.update(overrides)
    with pytest.raises(ObservationError) as caught:
        check_plugin_surface_boundary(**payload)
    assert caught.value.code == code


def _observation(**overrides: object) -> dict[str, object]:
    result = {
        "kind": "plugin_surface_boundary",
        "readable": True,
        "stored": False,
        "joins": False,
        "answered": False,
        "frozen": False,
        "name": "host.get_context",
        "listed": True,
        "contract": True,
        "implemented": True,
        "example": False,
        "wider_design": False,
        "unlisted_examples": _UNLISTED,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    result.update(overrides)
    return result


@pytest.mark.parametrize(
    ("name", "listed", "implemented", "example", "wider"),
    _ROWS,
)
def test_name(
    name: str,
    listed: bool,
    implemented: bool,
    example: bool,
    wider: bool,
) -> None:
    result = check_plugin_surface_boundary(name=name)
    assert result == _observation(
        name=name,
        listed=listed,
        contract=listed,
        implemented=implemented,
        example=example,
        wider_design=wider,
    )
    assert result["unlisted_examples"] == _UNLISTED
    for item in _UNLISTED:
        assert item not in {row[0] for row in _ROWS if row[1]}


def test_honest_true_claims_on_a_listed_name() -> None:
    result = check_plugin_surface_boundary(
        name="room.allow_join",
        claims_implemented=True,
        claims_contract=True,
        denies_wider=True,
    )
    assert result == _observation(
        name="room.allow_join",
        example=True,
    )


def test_honest_denials_on_an_unlisted_example() -> None:
    result = check_plugin_surface_boundary(
        name="room.on_message",
        denies_implemented=True,
        denies_contract=True,
        claims_wider=True,
    )
    assert result == _observation(
        name="room.on_message",
        listed=False,
        contract=False,
        implemented=False,
        example=True,
        wider_design=True,
    )


def test_inspect_is_listed_and_not_implemented() -> None:
    result = check_plugin_surface_boundary(
        name="inspect.get",
        claims_contract=True,
        denies_implemented=True,
        claims_wider=True,
    )
    assert result["listed"] is True
    assert result["implemented"] is False
    assert result["wider_design"] is True
    assert result["answered"] is False


def test_an_unlisted_example_is_not_implemented() -> None:
    _expect("not_implemented", name="object.on_position_change", claims_implemented=True)


def test_an_unlisted_example_is_wider_design() -> None:
    _expect("wider_design", name="room.on_policy_change", claims_contract=True)
    _expect("wider_design", name="object.on_state_change", denies_wider=True)


def test_a_listed_name_is_the_contract() -> None:
    _expect("is_the_contract", name="plugin.call", denies_contract=True)
    _expect("is_the_contract", name="room.on_join_request", claims_wider=True)
    _expect("is_listed", name="status.set", denies_implemented=True)


def test_inspect_claim_of_implementation() -> None:
    _expect("not_implemented", name="inspect.get", claims_implemented=True)
    _expect("is_the_contract", name="inspect.get", denies_contract=True)


def test_this_document_does_not_freeze_the_example() -> None:
    _expect("does_not_freeze", name="room.on_message", claims_frozen=True)
    _expect("does_not_freeze", name="event.ack", claims_frozen=True)


def test_does_not_answer() -> None:
    _expect("does_not_answer", answers=True)


def test_does_not_join() -> None:
    _expect("does_not_join", joins=True)


def test_holds_sol() -> None:
    _expect("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _expect("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _expect("routes_sol", routes_sol=True)


@pytest.mark.parametrize(
    "name",
    ("", " host.get_context", "host.get_context ", None, 1, b"host.get_context"),
)
def test_bad_name(name: object) -> None:
    _expect("bad_name", name=name)


@pytest.mark.parametrize(
    "name",
    ("schema_rejected", "permission_surface", "target", "filters", "commerce.on_sale"),
)
def test_a_name_outside_the_sets_is_not_decided_here(name: str) -> None:
    _expect("not_this_boundary", name=name, claims_implemented=True)


@pytest.mark.parametrize(
    "field",
    (
        "claims_implemented",
        "denies_implemented",
        "claims_contract",
        "denies_contract",
        "claims_wider",
        "denies_wider",
        "claims_frozen",
        "answers",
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
    _expect("bad_name", name="", claims_frozen=True)
    _expect("not_this_boundary", name="schema_rejected", claims_implemented=True)


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        check_plugin_surface_boundary("host.get_context")
