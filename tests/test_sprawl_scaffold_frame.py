"""A late neural frame yields. The HUD follows the frame that is shown."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_frame import ObservationError, check_scaffold_frame


def _frame(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "neural": "late",
        "presented": "scaffold",
        "hud_follows": "shown",
        "composites": True,
    }
    payload.update(overrides)
    return check_scaffold_frame(**payload)


def test_a_late_frame_presents_the_scaffold() -> None:
    result = _frame()
    assert result == {
        "kind": "scaffold_frame",
        "readable": True,
        "stored": False,
        "joins": False,
        "composites": True,
        "paints_rejected": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "neural": "late",
        "presented": "scaffold",
        "hud_follows": "shown",
    }


@pytest.mark.parametrize("neural", ["missing", "wrong"])
def test_a_bad_neural_frame_stays_on_the_scaffold(neural: str) -> None:
    result = _frame(neural=neural)
    assert result["neural"] == neural
    assert result["presented"] == "scaffold"
    assert result["draws"] is False


def test_a_shown_neural_frame_can_be_presented() -> None:
    result = _frame(neural="shown", presented="neural")
    assert result["neural"] == "shown"
    assert result["presented"] == "neural"
    assert result["hud_follows"] == "shown"
    assert result["paints_rejected"] is False


def test_a_shown_frame_can_still_present_the_scaffold() -> None:
    result = _frame(neural="shown", presented="scaffold")
    assert result["presented"] == "scaffold"


@pytest.mark.parametrize("neural", ["late", "missing", "wrong"])
def test_a_bad_frame_presented_as_neural_is_refused(neural: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _frame(neural=neural, presented="neural")
    assert caught.value.code == "scaffold_frame"


def test_a_hud_that_follows_the_neural_clock_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _frame(hud_follows="neural")
    assert caught.value.code == "hud_follows_shown"


def test_a_page_that_does_not_composite_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _frame(composites=False)
    assert caught.value.code == "page_composites"


def test_painting_a_rejected_step_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _frame(paints_rejected=True)
    assert caught.value.code == "rejected_step"


def test_a_draw_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _frame(draws=True)
    assert caught.value.code == "does_not_draw"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _frame(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"viewer_id": None},
        {"neural": "idle"},
        {"presented": "pixels"},
    ],
)
def test_a_missing_id_or_frame_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _frame(**overrides)
    assert caught.value.code in {"id_missing", "bad_frame"}


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _frame(**{flag: True})
    assert caught.value.code == flag
