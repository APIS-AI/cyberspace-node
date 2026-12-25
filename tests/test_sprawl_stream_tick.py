"""A stream tick is one shared step. It does not simulate and does not join."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_tick import ObservationError, check_stream_tick


def _tick(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "room_id": "room-9",
        "body_id": "body-1",
        "movement_rule": "walk",
        "position_x": 1,
        "position_y": 2,
        "position_z": 0.5,
        "once": True,
        "shared": True,
        "resolved": True,
    }
    payload.update(overrides)
    return check_stream_tick(**payload)


def test_accept_echoes_the_shared_step() -> None:
    result = _tick()
    assert result == {
        "kind": "stream_tick",
        "readable": True,
        "stored": False,
        "joins": False,
        "shared": True,
        "once": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "room_id": "room-9",
        "body_id": "body-1",
        "movement_rule": "walk",
        "position_x": 1,
        "position_y": 2,
        "position_z": 0.5,
    }


def test_open_node_space_is_still_one_step() -> None:
    result = _tick(room_id=None, movement_rule="node")
    assert result["room_id"] is None
    assert result["movement_rule"] == "node"
    assert result["once"] is True
    assert result["shared"] is True
    assert result["stored"] is False
    assert result["joins"] is False


def test_a_second_simulation_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _tick(once=False)
    assert caught.value.code == "once_per_room"


def test_a_private_tick_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _tick(shared=False)
    assert caught.value.code == "shared_tick"


def test_physics_is_not_per_connection() -> None:
    with pytest.raises(ObservationError) as caught:
        _tick(per_connection=True)
    assert caught.value.code == "once_per_room"


def test_an_unresolved_step_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _tick(resolved=False)
    assert caught.value.code == "not_resolved"


def test_a_draw_ahead_is_not_the_tick() -> None:
    with pytest.raises(ObservationError) as caught:
        _tick(drawn_ahead=True)
    assert caught.value.code == "next_packet"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _tick(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"body_id": None},
        {"room_id": ""},
        {"movement_rule": ""},
        {"position_x": float("nan")},
        {"position_y": "1"},
        {"position_z": None},
    ],
)
def test_a_missing_measure_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _tick(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["pixels", "skeleton", "camera"])
def test_paint_stays_off_the_node(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _tick(**{flag: True})
    assert caught.value.code == "not_on_the_node"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _tick(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_tick.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
