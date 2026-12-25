"""A stream delivery is one connection's copy. The stored position stays."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_delivery import ObservationError, check_stream_delivery


def _copy(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "connection_id": "conn-1",
        "body_id": "body-1",
        "room_id": "room-9",
        "position_x": 3,
        "position_y": 4,
        "position_z": 1,
        "action": "carry",
        "granted": True,
        "after_tick": True,
    }
    payload.update(overrides)
    return check_stream_delivery(**payload)


def test_accept_carries_the_body_for_one_connection() -> None:
    result = _copy()
    assert result == {
        "kind": "stream_delivery",
        "readable": True,
        "stored": False,
        "joins": False,
        "shared": False,
        "position_stays": True,
        "shown": True,
        "speech": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "connection_id": "conn-1",
        "body_id": "body-1",
        "room_id": "room-9",
        "position_x": 3,
        "position_y": 4,
        "position_z": 1,
        "action": "carry",
        "hint": None,
    }


def test_a_body_past_visual_range_leaves_this_copy() -> None:
    result = _copy(action="drop_body")
    assert result["shown"] is False
    assert result["speech"] is False
    assert result["position_x"] == 3
    assert result["position_stays"] is True
    assert result["stored"] is False
    assert result["shared"] is False
    assert result["joins"] is False


def test_speech_past_hearing_drops_and_the_body_stays() -> None:
    result = _copy(action="drop_speech")
    assert result["shown"] is True
    assert result["speech"] is False
    assert result["position_z"] == 1
    assert result["position_stays"] is True


def test_a_hidden_object_leaves_this_copy() -> None:
    result = _copy(action="hide", body_id="lamp-1")
    assert result["shown"] is False
    assert result["speech"] is False
    assert result["body_id"] == "lamp-1"
    assert result["position_stays"] is True
    assert result["stored"] is False


def test_a_hint_rides_on_this_copy() -> None:
    result = _copy(action="hint", hint="lamp")
    assert result["shown"] is True
    assert result["speech"] is True
    assert result["hint"] == "lamp"
    assert result["position_stays"] is True
    assert result["shared"] is False


def test_two_connections_do_not_share_a_copy() -> None:
    first = _copy(connection_id="conn-1", action="carry")
    second = _copy(connection_id="conn-2", action="drop_body")
    assert first["connection_id"] == "conn-1"
    assert first["shown"] is True
    assert second["connection_id"] == "conn-2"
    assert second["shown"] is False
    assert first["position_x"] == second["position_x"]
    assert first["shared"] is False
    assert second["shared"] is False


def test_a_copy_needs_a_grant() -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(granted=False)
    assert caught.value.code == "grant_required"


def test_the_hook_is_after_the_tick() -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(after_tick=False)
    assert caught.value.code == "after_the_tick"


def test_the_copy_is_not_shared() -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(shared=True)
    assert caught.value.code == "one_connection"


def test_the_stored_position_is_not_rewritten() -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(rewrites_position=True)
    assert caught.value.code == "position_stays"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("action", ["", "draw", "join", None])
def test_an_unknown_action_is_refused(action: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(action=action)
    assert caught.value.code == "bad_action"


def test_a_hint_needs_a_label() -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(action="hint")
    assert caught.value.code == "bad_hint"


def test_a_carry_does_not_take_a_hint() -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(hint="lamp")
    assert caught.value.code == "bad_hint"


@pytest.mark.parametrize("flag", ["pixels", "skeleton", "camera"])
def test_paint_stays_off_the_node(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(action="hint", hint="lamp", **{flag: True})
    assert caught.value.code == "not_on_the_node"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _copy(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_delivery.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
