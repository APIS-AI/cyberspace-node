"""What a wall stops is the owner's rule. The check does not move the body."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_stop import ObservationError, check_stream_stop


def _stop(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "wall_id": "wall-1",
        "owner_id": "owner-1",
        "room_id": "room-9",
        "blocking": True,
        "stops": True,
        "in_stream": True,
    }
    payload.update(overrides)
    return check_stream_stop(**payload)


def test_a_blocking_wall_stops_the_step() -> None:
    result = _stop()
    assert result == {
        "kind": "stream_stop",
        "readable": True,
        "stored": False,
        "joins": False,
        "moves": False,
        "in_stream": True,
        "set_by": "owner",
        "stops": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "wall_id": "wall-1",
        "owner_id": "owner-1",
        "room_id": "room-9",
        "blocking": True,
    }


def test_a_wall_the_owner_leaves_open_does_not_stop() -> None:
    result = _stop(blocking=False, stops=False)
    assert result["blocking"] is False
    assert result["stops"] is False
    assert result["set_by"] == "owner"
    assert result["moves"] is False
    assert result["in_stream"] is True
    assert result["stored"] is False


def test_open_node_space_can_name_the_wall() -> None:
    result = _stop(room_id=None)
    assert result["room_id"] is None
    assert result["stops"] is True
    assert result["moves"] is False


def test_a_stop_that_disagrees_with_the_mark_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stop(blocking=True, stops=False)
    assert caught.value.code == "not_the_mark"


def test_an_open_wall_that_stops_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stop(blocking=False, stops=True)
    assert caught.value.code == "not_the_mark"


def test_a_plugin_that_sets_the_stop_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stop(set_by="plugin")
    assert caught.value.code == "not_owner"


def test_a_wall_outside_the_stream_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stop(in_stream=False)
    assert caught.value.code == "not_in_stream"


def test_a_move_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stop(moves=True)
    assert caught.value.code == "does_not_move"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _stop(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"wall_id": None},
        {"owner_id": ""},
        {"room_id": ""},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _stop(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _stop(**{flag: True})
    assert caught.value.code == flag
