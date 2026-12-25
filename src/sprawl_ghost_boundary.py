"""Observe the ghosting boundary between protocol, relay, and renderer.

protocol/specs/SPRAWL_PREDICTIVE_GHOSTING_AND_TELEMETRY_SPEC_V1.md
Rendering Boundary, Relay Interaction, Node Responsibilities, and Latency Tiers.

Observation only. This module writes nothing, stores nothing, calls no Solana,
and keeps no balance. It does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a ghost-boundary check. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_TIERS = frozenset({"near_live", "long_latency"})


def _raise_if_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def _refuse_money(
    *,
    holds_sol: object,
    writes_balance: object,
    routes_sol: object,
) -> None:
    _raise_if_true(holds_sol, "holds_sol")
    _raise_if_true(writes_balance, "writes_balance")
    _raise_if_true(routes_sol, "routes_sol")


def check_render_boundary(
    *,
    defines_video: bool = False,
    defines_asset_format: bool = False,
    defines_weights: bool = False,
    defines_camera: bool = False,
    defines_animation: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """The protocol does not define a renderer. Nothing is stored."""
    _raise_if_true(defines_video, "renderer")
    _raise_if_true(defines_asset_format, "renderer")
    _raise_if_true(defines_weights, "renderer")
    _raise_if_true(defines_camera, "renderer")
    _raise_if_true(defines_animation, "renderer")
    _refuse_money(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    return {
        "kind": "render_boundary",
        "readable": True,
        "stored": False,
        "renderer_defined": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def check_relay_carry(
    *,
    carries_envelope: bool,
    understands_renderer: bool = False,
    predicted_as_canonical: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Relay carries the envelope and does not interpret a renderer."""
    if carries_envelope is not True:
        raise ObservationError("not_carried")
    _raise_if_true(understands_renderer, "renderer")
    _raise_if_true(predicted_as_canonical, "ghost_as_truth")
    _refuse_money(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    return {
        "kind": "relay_carry",
        "readable": True,
        "stored": False,
        "carries_envelope": True,
        "understands_renderer": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }


def check_latency_tier(
    *,
    tier: str,
    ghosting_assumed: bool,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
    latency_market: bool = False,
) -> dict[str, object]:
    """Name a latency tier. A latency market is deferred and is not a payment path."""
    if type(tier) is not str or tier not in _TIERS:
        raise ObservationError("bad_tier")
    if tier == "long_latency" and ghosting_assumed is not True:
        raise ObservationError("ghosting_required")
    if ghosting_assumed is not True and ghosting_assumed is not False:
        raise ObservationError("ghosting_required")
    _raise_if_true(latency_market, "latency_market")
    _refuse_money(
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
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
