"""An agent acts on the facts. The check does not perform the action."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_act import ObservationError, check_stream_act


def _act(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "reader_id": "agent-1",
        "body_id": "body-1",
        "room_id": "room-9",
        "action_room_id": "room-9",
        "stood_room_id": "room-1",
        "movement_rule": "walk",
        "reads_position": True,
        "reads_room": True,
        "reads_rule": True,
        "acts": True,
    }
    payload.update(overrides)
    return check_stream_act(**payload)


def test_an_agent_names_the_room_on_the_record() -> None:
    result = _act()
    assert result == {
        "kind": "stream_act",
        "readable": True,
        "stored": False,
        "joins": False,
        "acts": True,
        "performs": False,
        "draws": False,
        "moves_stand": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "reader_id": "agent-1",
        "body_id": "body-1",
        "room_id": "room-9",
        "action_room_id": "room-9",
        "stood_room_id": "room-1",
        "movement_rule": "walk",
    }


def test_the_stand_can_differ_from_the_body_room() -> None:
    result = _act(stood_room_id="room-1", room_id="room-9", action_room_id="room-9")
    assert result["stood_room_id"] == "room-1"
    assert result["room_id"] == "room-9"
    assert result["action_room_id"] == "room-9"
    assert result["moves_stand"] is False
    assert result["joins"] is False
    assert result["performs"] is False
    assert result["draws"] is False


def test_open_node_space_can_be_the_fact() -> None:
    result = _act(room_id=None, action_room_id=None, stood_room_id=None)
    assert result["room_id"] is None
    assert result["action_room_id"] is None
    assert result["stood_room_id"] is None
    assert result["acts"] is True
    assert result["performs"] is False


def test_a_record_that_does_not_act_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _act(acts=False)
    assert caught.value.code == "not_an_act"


@pytest.mark.parametrize(
    "overrides",
    [
        {"reads_position": False},
        {"reads_room": False},
        {"reads_rule": False},
    ],
)
def test_a_missing_fact_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _act(**overrides)
    assert caught.value.code == "facts_missing"


def test_an_action_that_names_another_room_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _act(action_room_id="room-8")
    assert caught.value.code == "fact_mismatch"


def test_performing_the_action_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _act(performs=True)
    assert caught.value.code == "does_not_perform"


def test_moving_the_stand_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _act(moves_stand=True)
    assert caught.value.code == "does_not_join"


def test_a_draw_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _act(draws=True)
    assert caught.value.code == "not_a_view"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _act(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"reader_id": None},
        {"body_id": ""},
        {"movement_rule": None},
        {"room_id": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _act(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _act(**{flag: True})
    assert caught.value.code == flag
