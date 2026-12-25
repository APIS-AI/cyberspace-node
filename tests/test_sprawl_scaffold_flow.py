"""An interpolated fill is not the stored position."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_flow import ObservationError, check_scaffold_flow


def _flow(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "from_frame": "frame-1",
        "to_frame": "frame-2",
        "fills": False,
    }
    payload.update(overrides)
    return check_scaffold_flow(**payload)


def test_no_fill_leaves_the_position_alone() -> None:
    result = _flow()
    assert result == {
        "kind": "scaffold_flow",
        "readable": True,
        "stored": False,
        "joins": False,
        "fills": False,
        "rejected": False,
        "replaces_position": False,
        "stores_fill": False,
        "measured": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "from_frame": "frame-1",
        "to_frame": "frame-2",
    }


def test_a_fill_between_two_frames_is_not_stored() -> None:
    result = _flow(fills=True)
    assert result["fills"] is True
    assert result["rejected"] is False
    assert result["stored"] is False
    assert result["replaces_position"] is False
    assert result["stores_fill"] is False
    assert result["draws"] is False
    assert result["measured"] is False


def test_a_rejected_step_is_left_unfilled() -> None:
    result = _flow(fills=False, rejected=True)
    assert result["fills"] is False
    assert result["rejected"] is True
    assert result["stored"] is False


def test_the_same_frame_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(to_frame="frame-1")
    assert caught.value.code == "same_frame"


def test_filling_a_rejected_step_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(fills=True, rejected=True)
    assert caught.value.code == "rejected_step"


def test_replacing_the_position_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(fills=True, replaces_position=True)
    assert caught.value.code == "not_the_position"


def test_storing_the_fill_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(fills=True, stores_fill=True)
    assert caught.value.code == "not_stored"


@pytest.mark.parametrize(
    "overrides",
    [
        {"rate_from": 60},
        {"rate_to": 120},
        {"rate_from": 60, "rate_to": 120},
    ],
)
def test_a_frame_rate_is_unmeasured(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(**overrides)
    assert caught.value.code == "unmeasured"


def test_drawing_the_fill_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(draws=True)
    assert caught.value.code == "does_not_draw"


def test_a_non_bool_fill_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(fills="yes")
    assert caught.value.code == "bad_fill"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"from_frame": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(**overrides)
    assert caught.value.code == "id_missing"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _flow(**{flag: True})
    assert caught.value.code == flag
