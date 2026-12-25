"""A participant on the card is a position. The skeleton stays off it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_figure import ObservationError, check_scaffold_figure


def _figure(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "participant_id": "person-1",
        "x": 1,
        "y": 2,
        "z": 3,
    }
    payload.update(overrides)
    return check_scaffold_figure(**payload)


def test_a_figure_is_an_id_and_a_position() -> None:
    result = _figure()
    assert result == {
        "kind": "scaffold_figure",
        "readable": True,
        "stored": False,
        "joins": False,
        "articulates": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "participant_id": "person-1",
        "x": 1,
        "y": 2,
        "z": 3,
        "status": None,
    }


def test_a_short_status_may_sit_beside_the_position() -> None:
    result = _figure(status="here")
    assert result["status"] == "here"
    assert result["articulates"] is False
    assert result["stored"] is False
    assert result["joins"] is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"joints": 15},
        {"movement_mode": "walk"},
        {"yaw": 0},
        {"pitch": 0.0},
        {"look_target": "speaker-1"},
    ],
)
def test_a_skeleton_field_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _figure(**overrides)
    assert caught.value.code == "not_on_the_card"


def test_articulating_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _figure(articulates=True)
    assert caught.value.code == "does_not_articulate"


@pytest.mark.parametrize("status", ["", "x" * 33])
def test_a_bad_status_is_refused(status: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _figure(status=status)
    assert caught.value.code == "bad_status"


def test_a_non_finite_position_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _figure(x=float("inf"))
    assert caught.value.code == "bad_position"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _figure(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"participant_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _figure(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _figure(**{flag: True})
    assert caught.value.code == flag
