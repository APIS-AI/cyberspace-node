"""Observation-only bouncer decision.

SPRAWL_EXECUTABLE_BOUNCER_PLUGIN_SPEC_V1.md sections 9, 11.1, 12, 13, and 14.
No imports. No I/O. Nothing stored. Does not admit anyone.
Does not open SQLite. Does not call Solana. There is no economic integration.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_bouncer_decision(
    *,
    identity_id,
    room_id,
    on_denylist,
    on_allowlist,
    over_capacity,
    default_mode,
    sandbox_ready=True,
    permission_ready=True,
    raw_traffic=False,
    outside_storage=False,
    assumes_final=False,
    cross_node=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(identity_id, "bad_identity")
    _nonempty_text(room_id, "bad_room")
    _require_bool(on_denylist)
    _require_bool(on_allowlist)
    _require_bool(over_capacity)
    _require_bool(sandbox_ready)
    _require_bool(permission_ready)
    if default_mode != "allow" and default_mode != "deny":
        raise ObservationError("bad_mode")
    _refuse_flag(raw_traffic, "raw_traffic")
    _refuse_flag(outside_storage, "outside_storage")
    _refuse_flag(assumes_final, "not_final")
    _refuse_flag(cross_node, "deferred")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")

    if sandbox_ready is False:
        decision = "deny"
        reason = "plugin_unavailable"
    elif permission_ready is False:
        decision = "deny"
        reason = "permission_unavailable"
    elif on_denylist:
        decision = "deny"
        reason = "denylist_match"
    elif on_allowlist:
        decision = "allow"
        reason = "allowlist_match"
    elif over_capacity:
        decision = "deny"
        reason = "capacity_limit_reached"
    elif default_mode == "allow":
        decision = "allow"
        reason = "default_allow"
    else:
        decision = "deny"
        reason = "default_deny"

    return {
        "kind": "bouncer_decision",
        "readable": True,
        "stored": False,
        "executed": False,
        "final": False,
        "decision": decision,
        "reason": reason,
        "identity_id": identity_id,
        "room_id": room_id,
    }
