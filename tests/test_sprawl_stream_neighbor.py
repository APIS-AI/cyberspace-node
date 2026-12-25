"""A neighbor room keeps its own physics. Looking across the line does not join."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_neighbor import ObservationError, check_stream_neighbor


def _neighbor(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "body_id": "body-1",
        "viewer_room_id": "spaceport",
        "body_room_id": "zero-g",
        "viewer_gravity": 9.8,
        "body_gravity": 0,
        "viewer_speed": 1.5,
        "body_speed": 0.4,
        "viewer_rule": "walk",
        "body_rule": "drift",
        "next_rule": "drift",
        "line_open": True,
    }
    payload.update(overrides)
    return check_stream_neighbor(**payload)


def test_a_spaceport_keeps_its_gravity_beside_a_zero_gravity_room() -> None:
    result = _neighbor()
    assert result == {
        "kind": "stream_neighbor",
        "readable": True,
        "stored": False,
        "joins": False,
        "grants_room": False,
        "simulates": False,
        "shared_gravity": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "body_id": "body-1",
        "viewer_room_id": "spaceport",
        "body_room_id": "zero-g",
        "viewer_gravity": 9.8,
        "body_gravity": 0,
        "viewer_speed": 1.5,
        "body_speed": 0.4,
        "viewer_rule": "walk",
        "body_rule": "drift",
        "next_rule": "drift",
    }


def test_matching_numbers_are_still_two_rules() -> None:
    result = _neighbor(
        body_gravity=9.8,
        body_speed=1.5,
        body_rule="walk",
        next_rule="walk",
    )
    assert result["viewer_gravity"] == 9.8
    assert result["body_gravity"] == 9.8
    assert result["shared_gravity"] is False
    assert result["next_rule"] == "walk"
    assert result["joins"] is False
    assert result["simulates"] is False


def test_the_same_room_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _neighbor(body_room_id="spaceport")
    assert caught.value.code == "same_room"


def test_a_closed_line_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _neighbor(line_open=False)
    assert caught.value.code == "line_closed"


def test_one_gravity_for_both_rooms_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _neighbor(shared_gravity=True)
    assert caught.value.code == "own_physics"


def test_a_next_step_that_uses_the_viewer_room_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _neighbor(next_rule="walk")
    assert caught.value.code == "own_physics"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _neighbor(joins=True)
    assert caught.value.code == "does_not_join"


def test_a_grant_of_the_other_room_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _neighbor(grants_room=True)
    assert caught.value.code == "does_not_grant"


def test_a_simulation_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _neighbor(simulates=True)
    assert caught.value.code == "does_not_simulate"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"viewer_id": None},
        {"body_room_id": ""},
        {"viewer_gravity": None},
        {"body_gravity": float("nan")},
        {"viewer_speed": -1},
        {"body_speed": -0.1},
        {"body_rule": ""},
        {"next_rule": None},
    ],
)
def test_a_missing_measure_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _neighbor(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _neighbor(**{flag: True})
    assert caught.value.code == flag
