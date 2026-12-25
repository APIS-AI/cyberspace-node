"""Parcel mutation lock: observe the refusal and write nothing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_parcel_mutation import (
    ParcelMutationError,
    check_parcel_boundary_edit,
    check_parcel_reshape,
    check_room_under_rental,
    check_walls_for_rent,
)


_QUIET = {
    "stored": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
    "settles_hold": False,
}


def _assert_quiet(result: dict[str, object]) -> None:
    for key, value in _QUIET.items():
        assert result[key] is value
    assert "lamports" not in result


def test_error_exposes_code() -> None:
    error = ParcelMutationError("rented_locked")
    assert isinstance(error, Exception)
    assert error.code == "rented_locked"


@pytest.mark.parametrize("action", ["delete", "move", "resize"])
def test_reshape_allowed_when_not_rented(action: str) -> None:
    result = check_parcel_reshape(rental_active=False, action=action)
    assert result["allowed"] is True
    assert result["action"] == action
    _assert_quiet(result)


@pytest.mark.parametrize("action", ["delete", "move", "resize"])
def test_reshape_refused_while_rented(action: str) -> None:
    with pytest.raises(ParcelMutationError) as caught:
        check_parcel_reshape(rental_active=True, action=action)
    assert caught.value.code == "rented_locked"


@pytest.mark.parametrize("action", ["paint", "edit", ""])
def test_reshape_unknown_action(action: str) -> None:
    with pytest.raises(ParcelMutationError) as caught:
        check_parcel_reshape(rental_active=False, action=action)
    assert caught.value.code == "bad_action"


def test_calls_are_keyword_only() -> None:
    with pytest.raises(TypeError):
        check_parcel_reshape(False, "move")  # type: ignore[misc]


@pytest.mark.parametrize("actor", ["landlord", "tenant"])
@pytest.mark.parametrize("action", ["create", "edit", "delete", "archive", "complete"])
def test_active_rental_refuses_both_actors(actor: str, action: str) -> None:
    with pytest.raises(ParcelMutationError) as caught:
        check_room_under_rental(
            rental_active=True,
            rooms_named=["room-a", "room-b"],
            room_id="room-a",
            action=action,
            actor=actor,
        )
    assert caught.value.code == "rented_locked"


def test_empty_room_list_is_not_a_rental() -> None:
    result = check_room_under_rental(
        rental_active=True,
        rooms_named=[],
        room_id="room-a",
        action="delete",
        actor="landlord",
    )
    assert result["not_a_rental"] is True
    assert result["not_covered"] is False
    assert result["allowed"] is True
    assert result["lock_lifted"] is False
    _assert_quiet(result)


def test_room_outside_the_list_is_not_covered() -> None:
    result = check_room_under_rental(
        rental_active=True,
        rooms_named=["room-a"],
        room_id="room-b",
        action="delete",
        actor="tenant",
    )
    assert result["not_covered"] is True
    assert result["not_a_rental"] is False
    assert result["allowed"] is True
    assert result["lock_lifted"] is False
    _assert_quiet(result)


@pytest.mark.parametrize("action", ["presence", "chat", "own_object"])
@pytest.mark.parametrize("actor", ["landlord", "tenant"])
def test_presence_stays_available(action: str, actor: str) -> None:
    result = check_room_under_rental(
        rental_active=True,
        rooms_named=["room-a"],
        room_id="room-a",
        action=action,
        actor=actor,
    )
    assert result["allowed"] is True
    assert result["lock_lifted"] is False
    assert result["not_covered"] is False
    assert result["action"] == action
    _assert_quiet(result)


def test_lock_lifts_when_rental_is_inactive() -> None:
    result = check_room_under_rental(
        rental_active=False,
        rooms_named=["room-a"],
        room_id="room-a",
        action="edit",
        actor="landlord",
    )
    assert result["lock_lifted"] is True
    assert result["allowed"] is True
    assert result["not_a_rental"] is False
    assert result["not_covered"] is False
    _assert_quiet(result)


def test_actor_is_required() -> None:
    with pytest.raises(ParcelMutationError) as caught:
        check_room_under_rental(
            rental_active=True,
            rooms_named=["room-a"],
            room_id="room-a",
            action="edit",
            actor="",
        )
    assert caught.value.code == "actor_required"


@pytest.mark.parametrize(
    "action",
    ["thickness", "bounds", "boundary", "create", "delete", "archive", "complete", "wall_object"],
)
def test_for_rent_wall_lock(action: str) -> None:
    with pytest.raises(ParcelMutationError) as caught:
        check_walls_for_rent(walls_locked=True, rooms_named=["room-a"], action=action)
    assert caught.value.code == "walls_locked"


@pytest.mark.parametrize("verb", ["create", "move", "change", "remove"])
def test_wall_object_verbs_are_locked(verb: str) -> None:
    with pytest.raises(ParcelMutationError) as caught:
        check_walls_for_rent(
            walls_locked=True,
            rooms_named=["room-a"],
            action=verb,
            field="wall",
        )
    assert caught.value.code == "walls_locked"


@pytest.mark.parametrize(
    "action",
    ["title", "purpose", "privacy", "chat_binding", "map_visibility", "entry", "collision"],
)
def test_title_stays_editable(action: str) -> None:
    result = check_walls_for_rent(walls_locked=True, rooms_named=["room-a"], action=action)
    assert result["allowed"] is True
    assert result["wall_object"] is False
    assert result["action"] == action
    _assert_quiet(result)


@pytest.mark.parametrize("action", ["presence", "chat"])
def test_presence_and_chat_stay_available_for_rent(action: str) -> None:
    result = check_walls_for_rent(walls_locked=True, rooms_named=["room-a"], action=action)
    assert result["allowed"] is True
    assert result["wall_object"] is False
    _assert_quiet(result)


def test_other_object_is_not_a_wall_object() -> None:
    result = check_walls_for_rent(
        walls_locked=True,
        rooms_named=["room-a"],
        action="move",
        field="chair",
    )
    assert result["allowed"] is True
    assert result["wall_object"] is False
    _assert_quiet(result)


def test_empty_for_rent_list_is_not_a_lock() -> None:
    with pytest.raises(ParcelMutationError) as caught:
        check_walls_for_rent(walls_locked=True, rooms_named=[], action="thickness")
    assert caught.value.code == "not_a_lock"


def test_unlocked_walls_allow_a_thickness_change() -> None:
    result = check_walls_for_rent(walls_locked=False, rooms_named=["room-a"], action="thickness")
    assert result["allowed"] is True
    assert result["wall_object"] is False
    _assert_quiet(result)


@pytest.mark.parametrize(
    "call",
    [
        lambda **flags: check_parcel_reshape(rental_active=False, action="move", **flags),
        lambda **flags: check_room_under_rental(
            rental_active=False,
            rooms_named=["room-a"],
            room_id="room-a",
            action="edit",
            actor="tenant",
            **flags,
        ),
        lambda **flags: check_walls_for_rent(
            walls_locked=False,
            rooms_named=["room-a"],
            action="title",
            **flags,
        ),
        lambda **flags: check_parcel_boundary_edit(
            rental_active=False,
            for_rent=False,
            rooms_named=["room-a"],
            action="add",
            actor="human",
            **flags,
        ),
    ],
)
@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(call: object, flag: str) -> None:
    with pytest.raises(ParcelMutationError) as caught:
        call(**{flag: True})  # type: ignore[operator]
    assert caught.value.code == flag


@pytest.mark.parametrize(
    "call",
    [
        lambda: check_parcel_reshape(rental_active=False, action="resize", lamports=0),
        lambda: check_room_under_rental(
            rental_active=False,
            rooms_named=["room-a"],
            room_id="room-a",
            action="chat",
            actor="landlord",
            lamports=1,
        ),
        lambda: check_walls_for_rent(
            walls_locked=False,
            rooms_named=["room-a"],
            action="title",
            lamports=0,
        ),
        lambda: check_parcel_boundary_edit(
            rental_active=False,
            for_rent=False,
            rooms_named=["room-a"],
            action="remove",
            actor="agent",
            lamports=0,
        ),
    ],
)
def test_lamports_raise_holds_sol(call: object) -> None:
    with pytest.raises(ParcelMutationError) as caught:
        call()  # type: ignore[operator]
    assert caught.value.code == "holds_sol"


def _boundary(actor: str, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "rental_active": False,
        "for_rent": False,
        "rooms_named": ["room-a"],
        "action": "add",
        "actor": actor,
    }
    payload.update(overrides)
    return check_parcel_boundary_edit(**payload)  # type: ignore[arg-type]


def _without_actor(result: dict[str, object]) -> dict[str, object]:
    kept = dict(result)
    kept.pop("actor")
    return kept


@pytest.mark.parametrize("actor", ["human", "agent"])
@pytest.mark.parametrize("action", ["add", "remove"])
def test_boundary_edit_is_the_same_for_a_human_and_an_agent(actor: str, action: str) -> None:
    result = _boundary(actor, action=action)
    assert result["allowed"] is True
    assert result["key"] == "parcel.reshape"
    assert result["granted"] is False
    assert result["applied"] is False
    assert "cells" not in result
    _assert_quiet(result)
    other = "agent" if actor == "human" else "human"
    assert _without_actor(result) == _without_actor(_boundary(other, action=action))


@pytest.mark.parametrize("actor", ["human", "agent"])
def test_boundary_edit_refuses_a_rental_and_a_listing(actor: str) -> None:
    with pytest.raises(ParcelMutationError) as rented:
        _boundary(actor, rental_active=True)
    assert rented.value.code == "rented_locked"
    with pytest.raises(ParcelMutationError) as listed:
        _boundary(actor, for_rent=True)
    assert listed.value.code == "walls_locked"
    with pytest.raises(ParcelMutationError) as both:
        _boundary(actor, rental_active=True, for_rent=True)
    assert both.value.code == "rented_locked"


def test_an_empty_room_list_is_not_a_boundary_lock() -> None:
    open_edit = _boundary("human", rental_active=True, for_rent=True, rooms_named=[])
    assert open_edit["not_a_rental"] is True
    assert open_edit["not_a_lock"] is True
    assert open_edit["applied"] is False
    assert open_edit["granted"] is False
    _assert_quiet(open_edit)


def test_boundary_edit_requires_an_actor_and_a_known_action() -> None:
    with pytest.raises(ParcelMutationError) as missing:
        _boundary("")
    assert missing.value.code == "actor_required"
    with pytest.raises(ParcelMutationError) as unknown:
        _boundary("human", action="resize")
    assert unknown.value.code == "bad_action"
    with pytest.raises(TypeError):
        check_parcel_boundary_edit(False, False, ["room-a"], "add", "human")  # type: ignore[misc]


def test_every_refusal_code() -> None:
    cases = [
        (
            "bad_action",
            lambda: check_parcel_reshape(rental_active=False, action="spin"),
        ),
        (
            "rented_locked",
            lambda: check_parcel_reshape(rental_active=True, action="resize"),
        ),
        (
            "actor_required",
            lambda: check_room_under_rental(
                rental_active=True,
                rooms_named=["room-a"],
                room_id="room-a",
                action="presence",
                actor="",
            ),
        ),
        (
            "walls_locked",
            lambda: check_walls_for_rent(
                walls_locked=True,
                rooms_named=["room-a"],
                action="bounds",
            ),
        ),
        (
            "not_a_lock",
            lambda: check_walls_for_rent(walls_locked=False, rooms_named=[], action="title"),
        ),
        (
            "holds_sol",
            lambda: check_parcel_reshape(rental_active=False, action="move", holds_sol=True),
        ),
        (
            "writes_balance",
            lambda: check_room_under_rental(
                rental_active=False,
                rooms_named=[],
                room_id="room-a",
                action="chat",
                actor="tenant",
                writes_balance=True,
            ),
        ),
        (
            "routes_sol",
            lambda: check_walls_for_rent(
                walls_locked=False,
                rooms_named=["room-a"],
                action="chat",
                routes_sol=True,
            ),
        ),
    ]
    seen: list[str] = []
    for code, call in cases:
        with pytest.raises(ParcelMutationError) as caught:
            call()
        assert caught.value.code == code
        seen.append(code)
    assert seen == [
        "bad_action",
        "rented_locked",
        "actor_required",
        "walls_locked",
        "not_a_lock",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ]
