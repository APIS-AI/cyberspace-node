"""Overlays and audio stay outside the diffusion. They follow the shown frame."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_scaffold_overlay import ObservationError, check_scaffold_overlay


def _overlay(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "overlay": "chat",
        "locked_to": "shown",
    }
    payload.update(overrides)
    return check_scaffold_overlay(**payload)


def test_chat_stays_outside_the_model() -> None:
    result = _overlay()
    assert result == {
        "kind": "scaffold_overlay",
        "readable": True,
        "stored": False,
        "joins": False,
        "locked_to": "shown",
        "baked": False,
        "in_diffusion": False,
        "draws": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "overlay": "chat",
    }


@pytest.mark.parametrize(
    "overlay",
    ["chat", "nametag", "reticle", "telemetry", "audio"],
)
def test_each_overlay_follows_the_shown_frame(overlay: str) -> None:
    result = _overlay(overlay=overlay)
    assert result["overlay"] == overlay
    assert result["locked_to"] == "shown"
    assert result["baked"] is False
    assert result["in_diffusion"] is False
    assert result["draws"] is False


def test_a_bad_overlay_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _overlay(overlay="pixels")
    assert caught.value.code == "bad_overlay"


def test_an_overlay_locked_to_another_frame_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _overlay(locked_to="neural")
    assert caught.value.code == "locked_to_shown"


@pytest.mark.parametrize("flag", ["baked", "in_diffusion"])
def test_baking_into_the_model_is_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _overlay(**{flag: True})
    assert caught.value.code == "outside_the_model"


def test_a_draw_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _overlay(draws=True)
    assert caught.value.code == "does_not_draw"


def test_a_join_is_refused() -> None:
    with pytest.raises(ObservationError) as caught:
        _overlay(joins=True)
    assert caught.value.code == "does_not_join"


@pytest.mark.parametrize(
    "overrides",
    [
        {"node_id": ""},
        {"viewer_id": None},
    ],
)
def test_a_missing_id_is_refused(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        _overlay(**overrides)
    assert caught.value.code == "id_missing"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_money_flags_are_refused(flag: str) -> None:
    with pytest.raises(ObservationError) as caught:
        _overlay(**{flag: True})
    assert caught.value.code == flag
