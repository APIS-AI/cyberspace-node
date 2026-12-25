"""Observe a local shard render decision.

protocol/specs/SPRAWL_SHARD_COST_POLICY_V0.md section 5.4.

A shard that fits the local policy renders live. One that does not falls
back to the ghost scaffold, unless the user overrides and renders anyway.
The ghost floor stays available.

Observation only. This module renders nothing, stores nothing, calls no
Solana, and returns no balance. It has no imports.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def check_render_decision(
    *,
    shard_id,
    fits_policy,
    user_override=False,
    live=False,
    ghost=False,
    ghost_available=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(shard_id, str) or shard_id == "":
        raise ObservationError("bad_shard")
    for flag in (
        fits_policy,
        user_override,
        live,
        ghost,
        ghost_available,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        _require_bool(flag)
    if ghost_available is not True:
        raise ObservationError("no_floor")
    if live is True and ghost is True:
        raise ObservationError("both_modes")
    if live is False and ghost is False:
        raise ObservationError("no_mode")
    if fits_policy is True:
        if live is not True or ghost is not False:
            raise ObservationError("must_render")
    elif user_override is not True:
        if ghost is not True or live is not False:
            raise ObservationError("over_budget")
    elif live is not True or ghost is not False:
        raise ObservationError("render_anyway")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "render_decision",
        "readable": True,
        "stored": False,
        "ghost_floor": True,
        "live": live,
        "shard_id": shard_id,
    }
