from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_skeleton_core as skeleton


def _check(truth: str = "absolute_position", **flags: bool) -> dict:
    params = {
        "deterministic": True,
        "agent_legible": True,
        "bounded": True,
        "permission_safe": True,
        "low_noise": True,
    }
    params.update(flags)
    return skeleton.check_skeleton_core(truth=truth, **params)


def _refuses(code: str, truth: str, **flags: bool) -> None:
    with pytest.raises(skeleton.ObservationError) as caught:
        _check(truth, **flags)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_accept_portal_traversal() -> None:
    assert _check("portal_traversal") == {
        "accepted": True,
        "truth": "portal_traversal",
    }


def test_internal_economy_refused() -> None:
    _refuses("economy_refused", "internal_economy")


def test_balance_refused() -> None:
    _refuses("economy_refused", "balance")


def test_plugin_movement_refused() -> None:
    _refuses("portal_not_plugin", "plugin_movement")


def test_quality_missing_when_flag_false() -> None:
    _refuses("quality_missing", "room_geometry", deterministic=False)


def test_truth_unknown() -> None:
    _refuses("truth_unknown", "weather")


def test_truth_missing() -> None:
    _refuses("truth_missing", "")


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        skeleton.check_skeleton_core(
            "absolute_position",
            True,
            True,
            True,
            True,
            True,
        )
