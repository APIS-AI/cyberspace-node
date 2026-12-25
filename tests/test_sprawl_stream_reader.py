"""One stream serves an agent and a human. The desk stays on the room you stand in."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_reader import ObservationError, check_stream_reader


def _reader(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "reader_id": "reader-1",
        "stream_id": "stream-1",
        "reader": "agent",
        "stood_room_id": "room-9",
        "desk_room_id": "room-9",
        "reads_position": True,
        "reads_room": True,
        "reads_rule": True,
        "draws": False,
        "wider": True,
    }
    payload.update(overrides)
    return check_stream_reader(**payload)


def test_an_agent_reads_facts_and_does_not_draw() -> None:
    result = _reader()
    assert result == {
        "kind": "stream_reader",
        "readable": True,
        "stored": False,
        "joins": False,
        "acts": False,
        "draws": False,
        "wider": True,
        "pixels_on_node": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "reader_id": "reader-1",
        "stream_id": "stream-1",
        "reader": "agent",
        "stood_room_id": "room-9",
        "desk_room_id": "room-9",
    }


def test_a_human_view_reads_the_same_stream_and_draws() -> None:
    result = _reader(reader="human", reader_id="view-1", draws=True)
    assert result["reader"] == "human"
    assert result["draws"] is True
    assert result["stream_id"] == "stream-1"
    assert result["acts"] is False
    assert result["pixels_on_node"] is False
    assert result["desk_room_id"] == "room-9"
    assert result["stored"] is False


def test_the_agent_and_the_human_share_one_stream() -> None:
    agent = _reader(reader_id="agent-1")
    human = _reader(reader="human", reader_id="view-1", draws=True)
    assert agent["stream_id"] == human["stream_id"]
    assert agent["draws"] is False
    assert human["draws"] is True
    assert agent["wider"] is True
    assert human["joins"] is False


def test_open_space_keeps_the_desk_on_no_room() -> None:
    result = _reader(stood_room_id=None, desk_room_id=None)
    assert result["stood_room_id"] is None
    assert result["desk_room_id"] is None
    assert result["wider"] is True
    assert result["joins"] is False


def test_an_agent_that_draws_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(draws=True)
    assert caught.value.code == "not_a_view"


def test_a_human_view_that_does_not_draw_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(reader="human", draws=False)
    assert caught.value.code == "view_draws"


@pytest.mark.parametrize("flag", ["reads_position", "reads_room", "reads_rule"])
def test_a_missing_fact_is_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(**{flag: False})
    assert caught.value.code == "facts_missing"


def test_the_desk_stays_on_the_room_you_stand_in() -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(desk_room_id="room-other")
    assert caught.value.code == "where_you_stand"


def test_the_desk_is_not_the_wider_read() -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(wider=False)
    assert caught.value.code == "wider_read"


def test_pixels_stay_off_the_node() -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(reader="human", draws=True, pixels_on_node=True)
    assert caught.value.code == "not_on_the_node"


def test_the_check_does_not_act() -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(acts=True)
    assert caught.value.code == "does_not_act"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("reader", ["", "plugin", "desk", None])
def test_a_bad_reader_is_refused(reader: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(reader=reader)
    assert caught.value.code == "bad_reader"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _reader(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_reader.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
