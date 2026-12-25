"""A portal on the card is a pair and one end. The shape stays off it."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_aperture import ObservationError, check_scaffold_aperture


def _aperture(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "portal_pair_id": "pair-1",
        "portal_id": "door-1",
        "room_id": "room-1",
        "open": True,
        "active": True,
        "placed": True,
    }
    payload.update(overrides)
    return check_scaffold_aperture(**payload)


def test_a_placed_end_names_its_room() -> None:
    result = _aperture()
    assert result == {
        "kind": "scaffold_aperture",
        "readable": True,
        "stored": False,
        "joins": False,
        "extrudes": False,
        "traverses": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "portal_pair_id": "pair-1",
        "portal_id": "door-1",
        "room_id": "room-1",
        "open": True,
        "active": True,
        "placed": True,
    }


def test_an_unplaced_end_may_name_no_room() -> None:
    result = _aperture(room_id="", placed=False, open=False, active=False)
    assert result["room_id"] == ""
    assert result["placed"] is False
    assert result["open"] is False
    assert result["active"] is False
    assert result["extrudes"] is False
    assert result["traverses"] is False
    assert result["joins"] is False


@pytest.mark.parametrize("shape", ["rectangle", "box", "cylinder", "point", "circle"])
def test_a_shape_is_refused(shape: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _aperture(shape=shape)
    assert caught.value.code == "not_on_the_card"


def test_extruding_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _aperture(extrudes=True)
    assert caught.value.code == "does_not_extrude"


def test_a_traverse_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _aperture(traverses=True)
    assert caught.value.code == "does_not_traverse"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _aperture(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"open": "yes"},
        {"active": 1},
        {"placed": None},
    ],
)
def test_a_non_bool_flag_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _aperture(**overrides)
    assert caught.value.code == "bad_aperture"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"portal_pair_id": None},
        {"portal_id": ""},
        {"room_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _aperture(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _aperture(**{flag: True})
    assert caught.value.code == flag
