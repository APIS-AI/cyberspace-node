"""A stream rule is shared for one room. It stores nothing and does not join."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_rule import ObservationError, check_stream_rule


def _rule(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "room_id": "room-9",
        "sight_meters": 40,
        "hearing_meters": 20,
        "gravity": 9.8,
        "speed_meters": 1.4,
        "blocking": ["wall-1"],
        "granted": True,
        "before_tick": True,
    }
    payload.update(overrides)
    return check_stream_rule(**payload)


def test_accept_echoes_the_shared_rule() -> None:
    result = _rule()
    assert result == {
        "kind": "stream_rule",
        "readable": True,
        "stored": False,
        "joins": False,
        "shared": True,
        "writes_position": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "room_id": "room-9",
        "sight_meters": 40,
        "hearing_meters": 20,
        "gravity": 9.8,
        "speed_meters": 1.4,
        "blocking": ("wall-1",),
    }
    assert "connection_id" not in result


def test_a_zero_gravity_room_is_its_own_rule() -> None:
    port = _rule(room_id="port", gravity=1, speed_meters=1.4)
    bay = _rule(room_id="bay", gravity=0, speed_meters=0, blocking=())
    assert port["gravity"] == 1
    assert bay["gravity"] == 0
    assert bay["speed_meters"] == 0
    assert bay["blocking"] == ()
    assert port["joins"] is False
    assert bay["joins"] is False
    assert port["shared"] is True
    assert bay["stored"] is False


def test_open_node_space_keeps_one_shared_rule() -> None:
    result = _rule(room_id=None, gravity=0)
    assert result["room_id"] is None
    assert result["shared"] is True
    assert result["joins"] is False
    assert result["stored"] is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"room_id": ""},
        {"sight_meters": -1},
        {"hearing_meters": float("nan")},
        {"gravity": float("inf")},
        {"speed_meters": -0.1},
        {"blocking": [""]},
        {"blocking": ["wall-1", "wall-1"]},
    ],
)
def test_a_bad_measure_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(**overrides)
    code = caught.value.code
    assert code in ("id_missing", "duplicate_blocker")


def test_a_duplicate_blocker_is_named() -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(blocking=("wall-1", "wall-1"))
    assert caught.value.code == "duplicate_blocker"


def test_blocking_is_a_list_of_ids() -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(blocking="wall-1")
    assert caught.value.code == "bad_blocking"


def test_a_rule_needs_a_grant() -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(granted=False)
    assert caught.value.code == "grant_required"


def test_the_hook_is_before_the_tick() -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(before_tick=False)
    assert caught.value.code == "before_the_tick"


@pytest.mark.parametrize("overrides", [{"shared": False}, {"per_connection": True}])
def test_physics_is_once_per_room(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(**overrides)
    assert caught.value.code == "once_per_room"


def test_the_rule_does_not_write_a_position() -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(writes_position=True)
    assert caught.value.code == "does_not_write"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["pixels", "skeleton", "camera"])
def test_paint_stays_off_the_node(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(**{flag: True})
    assert caught.value.code == "not_on_the_node"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _rule(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_rule.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
