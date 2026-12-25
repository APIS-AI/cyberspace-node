"""A graphics plugin reads the stream and draws. The scaffold and the viewport stay unbuilt."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_stream_view import ObservationError, check_stream_view


def _view(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "plugin_id": "plugin-1",
        "view": "scaffold",
        "reads": True,
        "draws": True,
    }
    payload.update(overrides)
    return check_stream_view(**payload)


def test_the_scaffold_reads_and_draws_and_stays_unbuilt() -> None:
    result = _view()
    assert result == {
        "kind": "stream_view",
        "readable": True,
        "stored": False,
        "joins": False,
        "reads": True,
        "draws": True,
        "built": False,
        "produces": False,
        "on_path": "none",
        "pixels_on_node": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "plugin_id": "plugin-1",
        "view": "scaffold",
    }


def test_the_neural_viewport_is_the_same_kind_of_plugin() -> None:
    result = _view(view="neural_viewport", plugin_id="viewport-1")
    assert result["view"] == "neural_viewport"
    assert result["reads"] is True
    assert result["draws"] is True
    assert result["built"] is False
    assert result["produces"] is False
    assert result["on_path"] == "none"
    assert result["pixels_on_node"] is False
    assert result["stored"] is False


@pytest.mark.parametrize("view", ["scaffold", "neural_viewport"])
def test_a_built_view_is_refused(view: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _view(view=view, built=True)
    assert caught.value.code == "unbuilt"


def test_a_plugin_that_does_not_read_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _view(reads=False)
    assert caught.value.code == "reads_only"


def test_a_plugin_that_does_not_draw_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _view(draws=False)
    assert caught.value.code == "view_draws"


def test_a_plugin_that_produces_the_stream_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _view(produces=True)
    assert caught.value.code == "does_not_produce"


@pytest.mark.parametrize("path", ["identity", "registry", "klaw"])
def test_those_servers_do_not_sit_on_the_path(path: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _view(on_path=path)
    assert caught.value.code == "not_on_the_path"


def test_pixels_stay_off_the_node() -> None:
    with pytest.raises(ObservationError) as caught:
        _view(pixels_on_node=True)
    assert caught.value.code == "not_on_the_node"


def test_looking_does_not_join() -> None:
    with pytest.raises(ObservationError) as caught:
        _view(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize("view", ["", "graphics", "matrix", None])
def test_a_bad_view_is_refused(view: object) -> None:
    with pytest.raises(ObservationError) as caught:
        _view(view=view)
    assert caught.value.code == "bad_view"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _view(**{flag: True})
    assert caught.value.code == flag


def test_the_check_does_not_import_the_runtime() -> None:
    text = Path(__file__).resolve().parents[1].joinpath("sprawl_stream_view.py").read_text(encoding="utf-8")
    assert "sprawl_node_runtime" not in text
    assert "import sprawl_stream_" not in text
