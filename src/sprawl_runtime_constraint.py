"""Observe runtime constraint claims without starting a runtime.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md sections 5 and 6.
Section 5 defers websocket streaming, heartbeat disconnect detection, ping/pong,
cross-node stream relays, full direct-message end-to-end crypto, room-level
ACLs, and interpreted physics. Section 6 keeps the runtime standalone,
SQLite-backed in v1, headless-capable, and independent from KLAW. App-specific
logic is pushed to a client, plugin, or forge. Presence publication gates
initial room-state delivery. Witness convergence does not block that delivery.
A presence hash mismatch past the grace window stops consumption. This
function does not start a runtime, does not store anything, opens no file,
socket, database, or clock, calls no Solana, and returns no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """A runtime constraint claim was refused. The code attribute names the refusal."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACCEPTED = frozenset(
    {
        "standalone",
        "sqlite",
        "headless",
        "independent_of_klaw",
        "presence_gates_delivery",
        "witness_does_not_block",
        "mismatch_stops",
    }
)

_DEFERRED = frozenset(
    {
        "websocket",
        "heartbeat_disconnect",
        "ping_pong",
        "cross_node_relay",
        "full_dm_e2e",
        "room_acl",
        "interpreted_physics",
    }
)

_REFUSALS = {
    "witness_blocks_delivery": "witness_not_gate",
    "mismatch_ignored": "mismatch_consumed",
    "app_logic": "push_to_plugin",
    "klaw_required": "not_independent",
}


def check_runtime_constraint(*, claim: str) -> dict:
    """Check one runtime constraint claim. Observation only.

    Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md sections 5 and 6.
    Section 5 defers websocket streaming, heartbeat disconnect detection,
    ping/pong, cross-node stream relays, full direct-message end-to-end crypto,
    room-level ACLs, and interpreted physics. Section 6 keeps the runtime
    standalone, SQLite-backed in v1, headless-capable, and independent from
    KLAW. App-specific logic is pushed to a client, plugin, or forge. Presence
    publication gates initial room-state delivery. Witness convergence does not
    block that delivery. A presence hash mismatch past the grace window stops
    consumption. This function does not start a runtime, does not store
    anything, opens no file, socket, database, or clock, calls no Solana, and
    returns no balance.
    """
    if not isinstance(claim, str) or claim == "":
        raise ObservationError("claim_missing")
    refusal = _REFUSALS.get(claim)
    if refusal is not None:
        raise ObservationError(refusal)
    if claim in _DEFERRED:
        raise ObservationError("deferred")
    if claim in _ACCEPTED:
        return {"accepted": True, "claim": claim}
    raise ObservationError("claim_unknown")
