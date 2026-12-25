"""A positions row carries the fields the pull returns. Pose stays off it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_wire import ObservationError, check_stream_wire


def _wire(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "entity_kind": "participant",
        "entity_id": "body-1",
        "room_id": "room-1",
        "x": 1.0,
        "y": 2.0,
        "z": 3.0,
        "vx": 0.5,
        "vy": 0.0,
        "vz": 0.0,
        "movement_mode": "walk",
        "heading_derived": True,
    }
    payload.update(overrides)
    return check_stream_wire(**payload)


def test_a_moving_row_keeps_the_pull_fields() -> None:
    result = _wire()
    assert result == {
        "kind": "stream_wire",
        "readable": True,
        "stored": False,
        "joins": False,
        "still": False,
        "on_the_row": False,
        "heading_on_wire": False,
        "look_on_wire": False,
        "heading_derived": True,
        "reads_stored_pose": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "entity_kind": "participant",
        "entity_id": "body-1",
        "room_id": "room-1",
        "x": 1.0,
        "y": 2.0,
        "z": 3.0,
        "vx": 0.5,
        "vy": 0.0,
        "vz": 0.0,
        "movement_mode": "walk",
    }


def test_a_still_body_is_a_zero_velocity() -> None:
    result = _wire(vx=0, vy=0, vz=0, movement_mode="run", heading_derived=False)
    assert result["still"] is True
    assert result["heading_derived"] is False
    assert result["movement_mode"] == "run"
    assert result["on_the_row"] is False
    assert result["stored"] is False


def test_open_node_space_can_be_the_room() -> None:
    result = _wire(room_id=None)
    assert result["room_id"] is None
    assert result["joins"] is False


@pytest.mark.parametrize("mode", ["idle", "", None, "fly"])
def test_idle_is_refused(mode: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _wire(movement_mode=mode)
    assert caught.value.code == "no_idle"


def test_a_mode_on_the_positions_row_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _wire(on_the_row=True)
    assert caught.value.code == "not_on_the_row"


@pytest.mark.parametrize(
    "flag",
    [
        "carries_yaw",
        "carries_pitch",
        "carries_action_state",
        "heading_on_wire",
        "look_on_wire",
    ],
)
def test_a_pose_field_on_the_wire_is_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _wire(**{flag: True})
    assert caught.value.code == "not_on_the_wire"


def test_a_heading_for_a_still_body_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _wire(vx=0, vy=0, vz=0, heading_derived=True)
    assert caught.value.code == "no_heading"


def test_a_stored_pose_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _wire(reads_stored_pose=True)
    assert caught.value.code == "not_stored"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _wire(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"entity_kind": None},
        {"entity_id": ""},
        {"room_id": ""},
        {"x": None},
        {"vy": float("nan")},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _wire(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _wire(**{flag: True})
    assert caught.value.code == flag
