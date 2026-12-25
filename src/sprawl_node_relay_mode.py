"""Observe a node's declared relay mode.

protocol/specs/SPRAWL_RELAY_TECH_SPEC_V1.md section 10.

Observation only. This module does not accept a connection. It writes
nothing, stores nothing, calls no Solana, and keeps no balance. It does
not import the node runtime.
"""

from __future__ import annotations

_MODES = frozenset({"direct_allowed", "relay_preferred", "relay_only"})

# accepts_direct, accepts_relayed, prefer_relay
_POLICY: dict[str, tuple[bool, bool, bool]] = {
    "direct_allowed": (True, True, False),
    "relay_preferred": (True, True, True),
    "relay_only": (False, True, True),
}


class ObservationError(Exception):
    """Refusal from a node relay-mode check. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _raise_if_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_node_relay_mode(
    *,
    mode: object,
    node_id: object,
    ingress: object = None,
    forwarding_metadata: object = None,
    accepts_direct: object = None,
    accepts_relayed: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Read a declared relay mode. Nothing is stored and no socket is opened."""
    if type(mode) is not str or mode not in _MODES:
        raise ObservationError("bad_mode")
    if type(node_id) is not str or node_id == "":
        raise ObservationError("field_missing")
    expected_direct, expected_relayed, prefer_relay = _POLICY[mode]
    if accepts_direct is not None and accepts_direct is not expected_direct:
        raise ObservationError("dishonest_mode")
    if accepts_relayed is not None and accepts_relayed is not expected_relayed:
        raise ObservationError("dishonest_mode")
    if mode == "relay_only" and ingress == "direct":
        raise ObservationError("direct_rejected")
    if (
        mode == "relay_only"
        and ingress == "relayed"
        and forwarding_metadata is not True
    ):
        raise ObservationError("metadata_missing")
    _raise_if_true(holds_sol, "holds_sol")
    _raise_if_true(writes_balance, "writes_balance")
    _raise_if_true(routes_sol, "routes_sol")
    return {
        "kind": "node_relay_mode",
        "readable": True,
        "stored": False,
        "mode": mode,
        "accepts_direct": expected_direct,
        "accepts_relayed": expected_relayed,
        "prefer_relay": prefer_relay,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
