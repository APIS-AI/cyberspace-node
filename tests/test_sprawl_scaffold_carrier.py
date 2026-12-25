"""The node transmits state. Pixels, meshes, and pose fields stay off the wire."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_carrier import ObservationError, check_scaffold_carrier


def _carrier(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "payload": "positions",
    }
    payload.update(overrides)
    return check_scaffold_carrier(**payload)


def test_a_positions_payload_is_the_pull_row() -> None:
    result = _carrier()
    assert result == {
        "kind": "scaffold_carrier",
        "readable": True,
        "stored": False,
        "joins": False,
        "carries_pixels": False,
        "carries_mesh": False,
        "carries_yaw": False,
        "carries_pitch": False,
        "carries_movement_mode": False,
        "carries_pose": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "payload": "positions",
    }


@pytest.mark.parametrize(
    "payload",
    ["scene_card", "positions", "room_messages", "object_channel_events"],
)
def test_each_allowed_payload_is_readable(payload: str) -> None:
    result = _carrier(payload=payload)
    assert result["payload"] == payload
    assert result["stored"] is False
    assert result["carries_pixels"] is False
    assert result["carries_mesh"] is False
    assert result["joins"] is False


def test_a_bad_payload_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _carrier(payload="pixels")
    assert caught.value.code == "bad_payload"


@pytest.mark.parametrize(
    ("flag", "code"),
    [
        ("carries_pixels", "never_pixels"),
        ("carries_mesh", "never_a_mesh"),
        ("carries_yaw", "not_on_the_wire"),
        ("carries_pitch", "not_on_the_wire"),
        ("carries_movement_mode", "not_on_the_wire"),
        ("carries_pose", "not_a_pose"),
        ("stores", "does_not_store"),
        ("joins", "does_not_join"),
    ],
)
def test_a_forbidden_carry_is_refused(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _carrier(**{flag: True})
    assert caught.value.code == code


def test_a_missing_node_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _carrier(node_id="")
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _carrier(**{flag: True})
    assert caught.value.code == flag
