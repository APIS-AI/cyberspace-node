"""An object-stream body is a node reading. It stores nothing and does not join."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_object_stream import ObservationError, check_object_stream_body


def _body(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "body_id": "body-1",
        "position_x": 1,
        "position_y": 2,
        "position_z": 0.5,
        "facing": 90,
        "velocity_x": 0,
        "velocity_y": 1,
        "velocity_z": 0,
        "room_id": "room-9",
        "movement_rule": "walk",
        "resolved": True,
    }
    payload.update(overrides)
    return check_object_stream_body(**payload)


def test_accept_echoes_the_resolved_body() -> None:
    result = _body()
    assert result == {
        "kind": "object_stream_body",
        "readable": True,
        "stored": False,
        "joins": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "produced_by": "node",
        "node_id": "node-1",
        "body_id": "body-1",
        "position_x": 1,
        "position_y": 2,
        "position_z": 0.5,
        "facing": 90,
        "velocity_x": 0,
        "velocity_y": 1,
        "velocity_z": 0,
        "room_id": "room-9",
        "movement_rule": "walk",
        "blocking": False,
    }


def test_open_node_space_keeps_the_rule_and_does_not_join() -> None:
    result = _body(room_id=None, movement_rule="node")
    assert result["room_id"] is None
    assert result["movement_rule"] == "node"
    assert result["joins"] is False
    assert result["stored"] is False
    assert result["produced_by"] == "node"


def test_a_blocking_wall_stays_a_body() -> None:
    result = _body(body_id="wall-1", blocking=True, velocity_x=0, velocity_y=0, velocity_z=0)
    assert result["blocking"] is True
    assert result["joins"] is False
    assert result["stored"] is False
    assert result["room_id"] == "room-9"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"body_id": None},
        {"position_x": None},
        {"position_y": True},
        {"position_z": float("nan")},
        {"facing": float("inf")},
        {"velocity_x": "0"},
        {"velocity_y": None},
        {"velocity_z": False},
        {"room_id": ""},
        {"movement_rule": ""},
    ],
)
def test_a_missing_measure_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _body(**overrides)
    assert caught.value.code == "id_missing"


def test_a_client_guess_is_not_the_record() -> None:
    with pytest.raises(ObservationError) as caught:
        _body(resolved=False)
    assert caught.value.code == "not_resolved"


@pytest.mark.parametrize("source", ["identity", "registry", "klaw", "client", "plugin"])
def test_only_the_node_produces_the_body(source: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _body(produced_by=source)
    assert caught.value.code == "not_node"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _body(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["pixels", "skeleton", "camera"])
def test_paint_stays_off_the_node(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _body(**{flag: True})
    assert caught.value.code == "not_on_the_node"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _body(**{flag: True})
    assert caught.value.code == flag


def test_blocking_is_a_bool() -> None:
    with pytest.raises(ObservationError) as caught:
        _body(blocking="wall")
    assert caught.value.code == "bad_blocking"
