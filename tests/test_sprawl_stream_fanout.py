"""Every connection that can see a body gets the one resolved copy."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_fanout import ObservationError, check_stream_fanout


def _fanout(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "body_id": "body-1",
        "room_id": "room-9",
        "movement_rule": "walk",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "copies": (
            ("conn-1", 1, 2, 3, "room-9", "walk"),
            ("conn-2", 1, 2, 3, "room-9", "walk"),
        ),
        "blind": ("conn-3",),
    }
    payload.update(overrides)
    return check_stream_fanout(**payload)


def test_two_connections_share_the_resolved_body() -> None:
    result = _fanout()
    assert result == {
        "kind": "stream_fanout",
        "readable": True,
        "stored": False,
        "joins": False,
        "once": True,
        "sends": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "body_id": "body-1",
        "room_id": "room-9",
        "movement_rule": "walk",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "connection_ids": ("conn-1", "conn-2"),
        "blind": ("conn-3",),
    }


def test_nobody_seeing_the_body_is_still_one_step() -> None:
    result = _fanout(copies=(), blind=())
    assert result["connection_ids"] == ()
    assert result["blind"] == ()
    assert result["once"] is True
    assert result["sends"] is False
    assert result["stored"] is False


def test_open_node_space_is_copied_with_no_room() -> None:
    result = _fanout(
        room_id=None,
        copies=(("conn-1", 1, 2, 3, None, "walk"),),
        blind=(),
    )
    assert result["room_id"] is None
    assert result["connection_ids"] == ("conn-1",)
    assert result["once"] is True


def test_a_different_position_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(copies=(("conn-1", 9, 2, 3, "room-9", "walk"),))
    assert caught.value.code == "shared_copy"


def test_a_different_room_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(copies=(("conn-1", 1, 2, 3, "room-8", "walk"),))
    assert caught.value.code == "shared_copy"


def test_a_different_rule_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(copies=(("conn-1", 1, 2, 3, "room-9", "run"),))
    assert caught.value.code == "shared_copy"


def test_a_blind_connection_on_the_copy_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(blind=("conn-1",))
    assert caught.value.code == "not_seen"


def test_a_second_simulation_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(once=False)
    assert caught.value.code == "once_per_room"


def test_a_send_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(sends=True)
    assert caught.value.code == "does_not_send"


def test_a_duplicate_connection_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(
            copies=(
                ("conn-1", 1, 2, 3, "room-9", "walk"),
                ("conn-1", 1, 2, 3, "room-9", "walk"),
            )
        )
    assert caught.value.code == "duplicate_connection"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"body_id": None},
        {"movement_rule": ""},
        {"position_x": None},
        {"position_z": float("inf")},
        {"copies": (("", 1, 2, 3, "room-9", "walk"),)},
        {"copies": "conn-1"},
        {"blind": ("",)},
    ],
)
def test_a_missing_copy_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(**overrides)
    assert caught.value.code in {"id_missing", "bad_copy"}


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _fanout(**{flag: True})
    assert caught.value.code == flag
