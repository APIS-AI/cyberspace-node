"""Paint stays an unbuilt plugin on top of the stream. Pixels stay off the node."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_paint import ObservationError, check_stream_paint


def _paint(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "plugin_id": "plugin-1",
        "paint": "matrix_game",
        "on_top": True,
    }
    payload.update(overrides)
    return check_stream_paint(**payload)


def test_matrix_game_stays_unbuilt_on_top_of_the_stream() -> None:
    result = _paint()
    assert result == {
        "kind": "stream_paint",
        "readable": True,
        "stored": False,
        "joins": False,
        "on_top": True,
        "built": False,
        "produces": False,
        "pixels_on_node": False,
        "mesh_on_wire": False,
        "hud_in_model": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "plugin_id": "plugin-1",
        "paint": "matrix_game",
    }


@pytest.mark.parametrize("paint", ["matrix_game", "skeleton", "camera"])
def test_each_paint_plugin_stays_unbuilt(paint: str) -> None:
    result = _paint(paint=paint)
    assert result["paint"] == paint
    assert result["on_top"] is True
    assert result["built"] is False
    assert result["produces"] is False
    assert result["pixels_on_node"] is False
    assert result["mesh_on_wire"] is False
    assert result["hud_in_model"] is False
    assert result["stored"] is False


@pytest.mark.parametrize("paint", ["matrix_game", "skeleton", "camera"])
def test_a_built_paint_plugin_is_refused(paint: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _paint(paint=paint, built=True)
    assert caught.value.code == "unbuilt"


def test_a_plugin_that_replaces_the_stream_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _paint(on_top=False)
    assert caught.value.code == "not_on_top"


def test_pixels_on_the_node_are_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _paint(pixels_on_node=True)
    assert caught.value.code == "not_on_the_node"


def test_a_mesh_on_the_wire_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _paint(mesh_on_wire=True)
    assert caught.value.code == "not_on_the_wire"


def test_a_hud_inside_the_model_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _paint(hud_in_model=True)
    assert caught.value.code == "outside_the_model"


def test_a_plugin_that_produces_the_stream_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _paint(produces=True)
    assert caught.value.code == "does_not_produce"


@pytest.mark.parametrize("paint", ["scaffold", "neural_viewport", "", None])
def test_another_name_is_refused(paint: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _paint(paint=paint)
    assert caught.value.code == "bad_paint"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _paint(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _paint(**{flag: True})
    assert caught.value.code == flag
