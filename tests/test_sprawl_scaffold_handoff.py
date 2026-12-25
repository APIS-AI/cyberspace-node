"""The scaffold hands geometry. The viewport resamples. The grid is not the contract."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_handoff import ObservationError, check_scaffold_handoff


def _hand(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewport_id": "view-1",
        "primitive_id": "prim-1",
        "asked_width": 1280,
        "asked_height": 720,
        "primitive_count": 4,
        "id_width": 1024,
        "viewport": "wireframe",
    }
    payload.update(overrides)
    return check_scaffold_handoff(**payload)


def test_a_wireframe_desk_takes_the_asked_resolution() -> None:
    result = _hand()
    assert result["kind"] == "scaffold_handoff"
    assert result["viewport"] == "wireframe"
    assert result["asked_width"] == 1280
    assert result["asked_height"] == 720
    assert result["primitive_id"] == "prim-1"
    assert result["resamples"] is False
    assert result["fixes_grid"] is False
    assert result["changes_scaffold"] is False
    assert result["rasterizes"] is False
    assert result["stored"] is False
    assert result["joins"] is False


def test_a_neural_viewport_resamples_into_its_own_grid() -> None:
    result = _hand(
        viewport="matrix_game",
        asked_width=864,
        asked_height=480,
        grid_width=30,
        grid_height=54,
    )
    assert result["viewport"] == "matrix_game"
    assert result["asked_width"] == 864
    assert result["grid_width"] == 30
    assert result["grid_height"] == 54
    assert result["resamples"] is True
    assert result["fixes_grid"] is False
    assert result["mask_on_scaffold"] is False


def test_wide_ids_cover_the_room() -> None:
    result = _hand(primitive_count=256, id_width=1000)
    assert result["primitive_count"] == 256
    assert result["id_width"] == 1000


def test_a_uint8_cap_holds_255() -> None:
    result = _hand(primitive_count=255, id_width=255)
    assert result["primitive_count"] == 255
    assert result["id_width"] == 255


def test_the_256th_primitive_on_a_uint8_mask_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _hand(primitive_count=256, id_width=255)
    assert caught.value.code == "ids_too_narrow"


def test_a_fixed_grid_contract_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _hand(asked_width=864, asked_height=480, fixes_grid=True)
    assert caught.value.code == "not_the_contract"


def test_a_mask_on_the_scaffold_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _hand(mask_on_scaffold=True)
    assert caught.value.code == "viewport_packs"


def test_a_checkpoint_that_changes_the_scaffold_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _hand(changes_scaffold=True)
    assert caught.value.code == "leaves_the_scaffold"


def test_rasterizing_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _hand(rasterizes=True)
    assert caught.value.code == "does_not_rasterize"


def test_half_a_grid_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _hand(grid_width=30)
    assert caught.value.code == "bad_grid"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _hand(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"viewport_id": None},
        {"primitive_id": ""},
        {"viewport": ""},
        {"asked_width": 0},
        {"asked_height": True},
        {"primitive_count": 0},
    ],
)
def test_a_missing_id_or_size_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _hand(**overrides)
    assert caught.value.code in {"id_missing", "bad_resolution", "bad_count"}


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _hand(**{flag: True})
    assert caught.value.code == flag
