"""A ghost yields when it conflicts. The stored position stays presented."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_ghost import ObservationError, check_scaffold_ghost


def _ghost(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "body_id": "body-1",
        "hard_x": 1,
        "hard_y": 2,
        "hard_z": 3,
        "ghost_x": 4,
        "ghost_y": 2,
        "ghost_z": 3,
        "yields": True,
    }
    payload.update(overrides)
    return check_scaffold_ghost(**payload)


def test_a_conflict_presents_the_hard_position() -> None:
    result = _ghost()
    assert result == {
        "kind": "scaffold_ghost",
        "readable": True,
        "stored": False,
        "joins": False,
        "conflict": True,
        "yields": True,
        "presented": "hard",
        "overwrites": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "body_id": "body-1",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "ghost_x": 4,
        "ghost_y": 2,
        "ghost_z": 3,
    }


def test_an_agreement_does_not_yield() -> None:
    result = _ghost(ghost_x=1, ghost_y=2, ghost_z=3, yields=False)
    assert result["conflict"] is False
    assert result["yields"] is False
    assert result["presented"] == "hard"
    assert result["position_x"] == 1
    assert result["stored"] is False
    assert result["overwrites"] is False


def test_a_conflict_that_does_not_yield_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(yields=False)
    assert caught.value.code == "ghost_yields"


def test_a_yield_with_no_conflict_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(ghost_x=1, yields=True)
    assert caught.value.code == "no_conflict"


def test_presenting_the_ghost_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(presented="ghost")
    assert caught.value.code == "ghost_yields"


def test_an_overwrite_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(overwrites=True)
    assert caught.value.code == "does_not_overwrite"


def test_storing_the_ghost_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(stores=True)
    assert caught.value.code == "not_stored"


def test_a_draw_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(draws=True)
    assert caught.value.code == "does_not_draw"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"body_id": None},
        {"hard_x": None},
        {"ghost_z": float("nan")},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _ghost(**{flag: True})
    assert caught.value.code == flag
