"""Movement state is a geometry reading. It stores nothing and holds no balance."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_movement_state import ObservationError, check_movement_state


def _state(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "current_room_id": "room-9",
        "last_movement_at": "2026-10-06T00:00:00Z",
        "derived_from_geometry": True,
    }
    payload.update(overrides)
    return check_movement_state(**payload)


def test_accept_echoes_geometry() -> None:
    result = _state()
    assert result == {
        "kind": "movement_state",
        "readable": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "current_room_id": "room-9",
        "last_movement_at": "2026-10-06T00:00:00Z",
    }


def test_open_node_space_has_no_room() -> None:
    result = _state(
        current_room_id=None,
        position_x=0,
        position_y=0.0,
        position_z=0,
    )
    assert result["kind"] == "movement_state"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["current_room_id"] is None
    assert result["position_x"] == 0
    assert result["position_y"] == 0.0
    assert result["position_z"] == 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": None},
        {"node_id": ""},
        {"position_x": None},
        {"position_y": None},
        {"position_z": None},
        {"last_movement_at": None},
        {"last_movement_at": ""},
    ],
)
def test_missing_identity_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _state(**overrides)
    assert caught.value.code == "id_missing"


def test_ui_cache_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _state(ui_cached=True)
    assert caught.value.code == "ui_cache"


def test_geometry_is_required() -> None:
    with pytest.raises(ObservationError) as caught:
        _state(derived_from_geometry=False)
    assert caught.value.code == "not_authoritative"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _state(**{flag: True})
    assert caught.value.code == flag
