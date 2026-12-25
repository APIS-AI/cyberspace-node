"""The room shell is the bounds on the card. Thickness and a mesh stay off it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_shell import ObservationError, check_scaffold_shell


def _shell(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "room_id": "room-1",
        "min_x": 0,
        "min_y": 0,
        "min_z": 0,
        "max_x": 10,
        "max_y": 8,
        "max_z": 12,
    }
    payload.update(overrides)
    return check_scaffold_shell(**payload)


def test_the_shell_is_the_room_box() -> None:
    result = _shell()
    assert result == {
        "kind": "scaffold_shell",
        "readable": True,
        "stored": False,
        "joins": False,
        "extrudes": False,
        "mesh": False,
        "planes": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "room_id": "room-1",
        "min_x": 0,
        "min_y": 0,
        "min_z": 0,
        "max_x": 10,
        "max_y": 8,
        "max_z": 12,
    }


def test_a_fractional_box_is_still_the_card() -> None:
    result = _shell(min_x=-1.5, max_x=2.5)
    assert result["min_x"] == -1.5
    assert result["max_x"] == 2.5
    assert result["extrudes"] is False
    assert result["stored"] is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"min_x": 10},
        {"min_y": 8},
        {"min_z": 12},
        {"max_x": 0},
        {"max_y": 0},
        {"max_z": 0},
    ],
)
def test_a_flat_or_inverted_box_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _shell(**overrides)
    assert caught.value.code == "not_a_box"


@pytest.mark.parametrize("axis", ["min_x", "min_y", "min_z", "max_x", "max_y", "max_z"])
def test_a_non_finite_bound_is_refused(axis: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _shell(**{axis: float("nan")})
    assert caught.value.code == "bad_bounds"


@pytest.mark.parametrize(
    "overrides",
    [
        {"thickness": 0.2},
        {"frame_rate": 120},
        {"mesh": True},
        {"planes": True},
    ],
)
def test_paint_fields_stay_off_the_card(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _shell(**overrides)
    assert caught.value.code == "not_on_the_card"


def test_extruding_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _shell(extrudes=True)
    assert caught.value.code == "does_not_extrude"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _shell(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"room_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _shell(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _shell(**{flag: True})
    assert caught.value.code == flag
