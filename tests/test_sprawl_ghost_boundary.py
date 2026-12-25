from __future__ import annotations

import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_ghost_boundary as boundary


_RENDER = {
    "kind": "render_boundary",
    "readable": True,
    "stored": False,
    "renderer_defined": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_RELAY = {
    "kind": "relay_carry",
    "readable": True,
    "stored": False,
    "carries_envelope": True,
    "understands_renderer": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}

_MONEY = ("holds_sol", "writes_balance", "routes_sol")


def _latency(tier: str, ghosting_assumed: bool) -> dict[str, object]:
    return {
        "kind": "latency_tier",
        "tier": tier,
        "ghosting_assumed": ghosting_assumed,
        "stored": False,
        "readable": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def _refuses(fn, code: str, **kwargs: object) -> None:
    with pytest.raises(boundary.ObservationError) as caught:
        fn(**kwargs)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_render_boundary_accept() -> None:
    seen = boundary.check_render_boundary()
    assert seen == _RENDER
    again = boundary.check_render_boundary(
        defines_video=False,
        defines_asset_format=False,
        defines_weights=False,
        defines_camera=False,
        defines_animation=False,
    )
    assert again == _RENDER
    assert again["stored"] is False
    assert again["renderer_defined"] is False


@pytest.mark.parametrize(
    "flag",
    [
        "defines_video",
        "defines_asset_format",
        "defines_weights",
        "defines_camera",
        "defines_animation",
    ],
)
def test_render_refuses_renderer(flag: str) -> None:
    _refuses(boundary.check_render_boundary, "renderer", **{flag: True})


@pytest.mark.parametrize("flag", _MONEY)
def test_render_refuses_money(flag: str) -> None:
    _refuses(boundary.check_render_boundary, flag, **{flag: True})


def test_render_boundary_positional() -> None:
    with pytest.raises(TypeError):
        boundary.check_render_boundary(True)  # type: ignore[misc]


def test_relay_carry_accept() -> None:
    seen = boundary.check_relay_carry(carries_envelope=True)
    assert seen == _RELAY
    again = boundary.check_relay_carry(
        carries_envelope=True,
        understands_renderer=False,
        predicted_as_canonical=False,
    )
    assert again == _RELAY
    assert again["carries_envelope"] is True
    assert again["understands_renderer"] is False
    assert again["stored"] is False


@pytest.mark.parametrize("value", [False, None])
def test_relay_refuses_not_carried(value: object) -> None:
    _refuses(boundary.check_relay_carry, "not_carried", carries_envelope=value)


def test_relay_refuses_renderer() -> None:
    _refuses(
        boundary.check_relay_carry,
        "renderer",
        carries_envelope=True,
        understands_renderer=True,
    )


def test_relay_refuses_ghost_as_truth() -> None:
    _refuses(
        boundary.check_relay_carry,
        "ghost_as_truth",
        carries_envelope=True,
        predicted_as_canonical=True,
    )


@pytest.mark.parametrize("flag", _MONEY)
def test_relay_refuses_money(flag: str) -> None:
    _refuses(
        boundary.check_relay_carry,
        flag,
        carries_envelope=True,
        **{flag: True},
    )


def test_relay_carry_positional() -> None:
    with pytest.raises(TypeError):
        boundary.check_relay_carry(True)  # type: ignore[misc]


def test_latency_near_live_without_ghosting() -> None:
    seen = boundary.check_latency_tier(tier="near_live", ghosting_assumed=False)
    assert seen == _latency("near_live", False)


def test_latency_near_live_with_ghosting() -> None:
    seen = boundary.check_latency_tier(tier="near_live", ghosting_assumed=True)
    assert seen == _latency("near_live", True)


def test_latency_long_with_ghosting() -> None:
    seen = boundary.check_latency_tier(tier="long_latency", ghosting_assumed=True)
    assert seen == _latency("long_latency", True)
    assert seen["stored"] is False
    assert seen["readable"] is True


@pytest.mark.parametrize("tier", ["live", "", None, "near-live"])
def test_latency_refuses_bad_tier(tier: object) -> None:
    _refuses(
        boundary.check_latency_tier,
        "bad_tier",
        tier=tier,
        ghosting_assumed=False,
    )


@pytest.mark.parametrize("assumed", [False, None])
def test_latency_long_requires_ghosting(assumed: object) -> None:
    _refuses(
        boundary.check_latency_tier,
        "ghosting_required",
        tier="long_latency",
        ghosting_assumed=assumed,
    )


def test_latency_near_live_refuses_non_bool_ghosting() -> None:
    _refuses(
        boundary.check_latency_tier,
        "ghosting_required",
        tier="near_live",
        ghosting_assumed=None,
    )


def test_latency_refuses_latency_market() -> None:
    _refuses(
        boundary.check_latency_tier,
        "latency_market",
        tier="near_live",
        ghosting_assumed=False,
        latency_market=True,
    )
    _refuses(
        boundary.check_latency_tier,
        "latency_market",
        tier="long_latency",
        ghosting_assumed=True,
        latency_market=True,
    )


@pytest.mark.parametrize("flag", _MONEY)
def test_latency_refuses_money(flag: str) -> None:
    _refuses(
        boundary.check_latency_tier,
        flag,
        tier="near_live",
        ghosting_assumed=False,
        **{flag: True},
    )
    _refuses(
        boundary.check_latency_tier,
        flag,
        tier="long_latency",
        ghosting_assumed=True,
        **{flag: True},
    )


def test_latency_tier_positional() -> None:
    with pytest.raises(TypeError):
        boundary.check_latency_tier("near_live", False)  # type: ignore[misc]
