"""Skeleton forbidden-field observation tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_skeleton_forbidden import ObservationError, check_skeleton_forbidden


def _observe(**overrides):
    kwargs = {"shard_id": "shard-1", "field": "param_count"}
    kwargs.update(overrides)
    return check_skeleton_forbidden(**kwargs)


def _expect_code(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _observe(**overrides)
    assert caught.value.code == code


def _record(field, **overrides):
    observed = _observe(field=field, **overrides)
    assert observed == {
        "kind": "skeleton_forbidden",
        "readable": True,
        "stored": False,
        "ignored": True,
        "authoritative": False,
        "field": field,
        "shard_id": "shard-1",
    }
    assert "balance" not in observed
    return observed


@pytest.mark.parametrize(
    "field",
    [
        "param_count",
        "PARAM_COUNT",
        "vram_estimate",
        "Vram_Estimate",
        "inference_ms_estimate",
        "INFERENCE_MS_ESTIMATE",
        "render_cost_tier",
        "Render_Cost_Tier",
    ],
)
def test_exact_forbidden_name(field):
    _record(field)


def test_substring_forbidden_name():
    _record("GPU_Cost")


def test_clean_field():
    _expect_code("not_a_cost_field", field="intended_quality_tier")


@pytest.mark.parametrize("shard_id", ["", None, 0])
def test_bad_shard(shard_id):
    _expect_code("bad_shard", shard_id=shard_id)


@pytest.mark.parametrize("field", ["", None, 0])
def test_bad_field(field):
    _expect_code("bad_field", field=field)


def test_trusted_cost():
    _expect_code("trusted_cost", ignored=False)


def test_used_for_budget():
    _expect_code("used_for_budget", used_for_budget=True)


def test_holds_sol():
    _expect_code("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect_code("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect_code("routes_sol", routes_sol=True)


@pytest.mark.parametrize(
    "flag",
    [
        "present",
        "ignored",
        "used_for_budget",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ],
)
def test_dishonest_claim(flag):
    _expect_code("dishonest_claim", **{flag: 1})


def test_present_does_not_change_refusal():
    assert _observe(present=True) == _observe(present=False)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_skeleton_forbidden("shard-1", "param_count")
