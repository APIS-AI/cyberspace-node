"""Tests for the world-skeleton plugin boundary observation."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_skeleton_plugin_boundary import (
    ObservationError,
    check_skeleton_plugin_boundary,
)


def test_plugin_accept():
    observed = check_skeleton_plugin_boundary(feature="scaffold")
    assert observed == {
        "accepted": True,
        "layer": "plugin",
        "feature": "scaffold",
    }


def test_core_accept():
    observed = check_skeleton_plugin_boundary(feature="movement")
    assert observed == {
        "accepted": True,
        "layer": "core",
        "feature": "movement",
    }


def test_logic_over_substrate_stays_plugin():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_plugin_boundary(feature="logic_over_substrate")
    assert caught.value.code == "stays_plugin"


def test_economy_refused():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_plugin_boundary(feature="balance")
    assert caught.value.code == "economy_refused"


def test_feature_missing():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_plugin_boundary(feature="")
    assert caught.value.code == "feature_missing"
    with pytest.raises(ObservationError) as caught:
        check_skeleton_plugin_boundary(feature=None)
    assert caught.value.code == "feature_missing"


def test_feature_unknown():
    with pytest.raises(ObservationError) as caught:
        check_skeleton_plugin_boundary(feature="combat")
    assert caught.value.code == "feature_unknown"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_skeleton_plugin_boundary("movement")
