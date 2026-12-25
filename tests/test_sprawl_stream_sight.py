"""Sight can cross an open room line. Looking does not join or grant the room."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_sight import ObservationError, check_stream_sight


def _sight(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "body_id": "body-1",
        "viewer_room_id": "room-9",
        "body_room_id": "room-9",
        "viewer_x": 0,
        "viewer_y": 0,
        "viewer_z": 0,
        "body_x": 3,
        "body_y": 4,
        "body_z": 0,
        "sight_meters": 5,
        "line_open": True,
        "blocking": False,
    }
    payload.update(overrides)
    return check_stream_sight(**payload)


def test_a_body_at_the_sight_edge_is_in_the_stream() -> None:
    result = _sight()
    assert result["kind"] == "stream_sight"
    assert result["in_stream"] is True
    assert result["body_room_id"] == "room-9"
    assert result["joins"] is False
    assert result["grants_room"] is False
    assert result["stored"] is False
    assert result["sight_meters"] == 5
    assert result["blocking"] is False


def test_a_body_past_the_volume_stays_out() -> None:
    result = _sight(sight_meters=4)
    assert result["in_stream"] is False
    assert result["body_room_id"] == "room-9"
    assert result["joins"] is False
    assert result["stored"] is False


def test_the_same_room_does_not_need_the_line() -> None:
    result = _sight(line_open=False)
    assert result["in_stream"] is True
    assert result["body_room_id"] == "room-9"
    assert result["joins"] is False


def test_an_open_line_keeps_the_other_room() -> None:
    result = _sight(body_room_id="room-8", body_x=1, body_y=0, body_z=0, sight_meters=2)
    assert result["in_stream"] is True
    assert result["viewer_room_id"] == "room-9"
    assert result["body_room_id"] == "room-8"
    assert result["joins"] is False
    assert result["grants_room"] is False
    assert result["stored"] is False


def test_a_closed_line_keeps_the_body_out_and_keeps_its_room() -> None:
    result = _sight(body_room_id="room-8", body_x=0, body_y=0, body_z=0, line_open=False)
    assert result["in_stream"] is False
    assert result["body_room_id"] == "room-8"
    assert result["joins"] is False
    assert result["grants_room"] is False


def test_a_blocking_wall_cuts_the_view() -> None:
    same = _sight(blocking=True)
    crossed = _sight(body_room_id="room-8", body_x=1, blocking=True)
    assert same["in_stream"] is False
    assert same["blocking"] is True
    assert crossed["in_stream"] is False
    assert crossed["body_room_id"] == "room-8"
    assert crossed["joins"] is False


def test_open_space_is_one_volume() -> None:
    result = _sight(viewer_room_id=None, body_room_id=None, line_open=False)
    assert result["in_stream"] is True
    assert result["viewer_room_id"] is None
    assert result["body_room_id"] is None
    assert result["joins"] is False


def test_leaving_open_space_needs_an_open_line() -> None:
    closed = _sight(viewer_room_id=None, body_room_id="room-8", line_open=False, body_x=0)
    opened = _sight(viewer_room_id=None, body_room_id="room-8", line_open=True, body_x=0)
    assert closed["in_stream"] is False
    assert closed["body_room_id"] == "room-8"
    assert opened["in_stream"] is True
    assert opened["grants_room"] is False


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _sight(joins=True)
    assert caught.value.code == "does_not_join"


def test_looking_does_not_grant_the_room() -> None:
    with pytest.raises(ObservationError) as caught:
        _sight(body_room_id="room-8", grants_room=True)
    assert caught.value.code == "does_not_grant"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"viewer_id": None},
        {"body_id": ""},
        {"viewer_room_id": ""},
        {"body_room_id": ""},
        {"viewer_x": float("nan")},
        {"body_y": None},
        {"sight_meters": -1},
    ],
)
def test_a_missing_measure_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _sight(**overrides)
    assert caught.value.code == "id_missing"


def test_the_line_is_a_bool() -> None:
    with pytest.raises(ObservationError) as caught:
        _sight(line_open="open")
    assert caught.value.code == "bad_line"


def test_blocking_is_a_bool() -> None:
    with pytest.raises(ObservationError) as caught:
        _sight(blocking="wall")
    assert caught.value.code == "bad_blocking"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _sight(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_sight.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
