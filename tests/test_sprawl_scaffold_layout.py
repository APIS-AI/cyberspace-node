"""Two cards are a local note. The protocol does not assign a stage."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_layout import ObservationError, check_scaffold_layout


def _layout(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "gpu_count": 0,
        "presented": "scaffold",
    }
    payload.update(overrides)
    return check_scaffold_layout(**payload)


def test_no_card_still_shows_the_room() -> None:
    result = _layout()
    assert result == {
        "kind": "scaffold_layout",
        "readable": True,
        "stored": False,
        "joins": False,
        "requires_two": False,
        "assigns": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "gpu_count": 0,
        "presented": "scaffold",
        "card_index": None,
        "stage_on_card": None,
    }


@pytest.mark.parametrize("gpu_count", [1, 2])
def test_one_card_or_two_may_present_the_paint(gpu_count: int) -> None:
    result = _layout(gpu_count=gpu_count, presented="neural")
    assert result["gpu_count"] == gpu_count
    assert result["presented"] == "neural"
    assert result["card_index"] is None
    assert result["stage_on_card"] is None
    assert result["requires_two"] is False
    assert result["assigns"] is False


def test_two_cards_may_still_present_the_scaffold() -> None:
    result = _layout(gpu_count=2, presented="scaffold")
    assert result["presented"] == "scaffold"
    assert result["assigns"] is False


def test_paint_with_no_card_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _layout(presented="neural")
    assert caught.value.code == "shows_the_room"


@pytest.mark.parametrize(
    "overrides",
    [
        {"card_index": 0},
        {"stage_on_card": "viewport"},
        {"card_index": 1, "stage_on_card": "scaffold"},
    ],
)
def test_naming_a_card_is_a_local_note(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _layout(gpu_count=2, presented="neural", **overrides)
    assert caught.value.code == "local_note"


def test_requiring_two_cards_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _layout(gpu_count=2, requires_two=True)
    assert caught.value.code == "not_required"


def test_assigning_a_card_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _layout(assigns=True)
    assert caught.value.code == "does_not_assign"


@pytest.mark.parametrize("gpu_count", [-1, True, "2"])
def test_a_bad_count_is_refused(gpu_count: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _layout(gpu_count=gpu_count)
    assert caught.value.code == "bad_layout"


def test_an_unknown_presentation_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _layout(presented="dit")
    assert caught.value.code == "bad_layout"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"viewer_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _layout(**overrides)
    assert caught.value.code == "id_missing"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _layout(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _layout(**{flag: True})
    assert caught.value.code == flag
