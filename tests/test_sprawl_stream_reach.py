"""Visual range and hearing belong to one connection. Physics belongs to the room."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_reach import ObservationError, check_stream_reach


def _reach(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "connection_id": "conn-1",
        "room_id": "room-9",
        "stand_x": 1,
        "stand_y": 2,
        "stand_z": 0,
        "visual_meters": 12,
        "hearing_meters": 8,
        "gravity": 9.8,
        "speed_meters": 1.4,
    }
    payload.update(overrides)
    return check_stream_reach(**payload)


def test_accept_echoes_one_connection_and_the_room_physics() -> None:
    result = _reach()
    assert result == {
        "kind": "stream_reach",
        "readable": True,
        "stored": False,
        "joins": False,
        "writes_position": False,
        "per_connection": True,
        "physics_shared": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "connection_id": "conn-1",
        "room_id": "room-9",
        "stand_x": 1,
        "stand_y": 2,
        "stand_z": 0,
        "visual_meters": 12,
        "hearing_meters": 8,
        "gravity": 9.8,
        "speed_meters": 1.4,
    }


def test_two_connections_share_physics_and_keep_their_own_range() -> None:
    first = _reach(connection_id="near", stand_x=1, visual_meters=4, hearing_meters=3)
    second = _reach(connection_id="far", stand_x=20, visual_meters=30, hearing_meters=2)
    assert first["visual_meters"] == 4
    assert second["visual_meters"] == 30
    assert first["stand_x"] == 1
    assert second["stand_x"] == 20
    assert first["gravity"] == second["gravity"]
    assert first["speed_meters"] == second["speed_meters"]
    assert first["physics_shared"] is True
    assert second["per_connection"] is True
    assert first["writes_position"] is False
    assert second["stored"] is False


def test_zero_gravity_is_still_one_result() -> None:
    result = _reach(gravity=0, speed_meters=0)
    assert result["gravity"] == 0
    assert result["speed_meters"] == 0
    assert result["physics_shared"] is True
    assert result["per_connection"] is True


def test_open_node_space_keeps_the_stand() -> None:
    result = _reach(room_id=None, stand_x=0, stand_y=0.0, stand_z=0)
    assert result["room_id"] is None
    assert result["stand_y"] == 0.0
    assert result["joins"] is False


def test_a_shared_visual_range_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _reach(shared_range=True)
    assert caught.value.code == "per_connection"


def test_a_range_that_is_not_per_connection_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _reach(per_connection=False)
    assert caught.value.code == "per_connection"


def test_physics_for_one_connection_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _reach(physics_per_connection=True)
    assert caught.value.code == "physics_once"


def test_physics_that_is_not_shared_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _reach(physics_shared=False)
    assert caught.value.code == "physics_once"


def test_a_negative_range_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _reach(visual_meters=-1)
    assert caught.value.code == "id_missing"


def test_the_stand_is_not_a_write() -> None:
    with pytest.raises(ObservationError) as caught:
        _reach(writes_position=True)
    assert caught.value.code == "does_not_write"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _reach(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"connection_id": ""},
        {"stand_z": None},
        {"hearing_meters": float("nan")},
        {"gravity": float("inf")},
    ],
)
def test_a_missing_identity_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _reach(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _reach(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_reach.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
