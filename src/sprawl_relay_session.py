"""Observe a relay session record.

protocol/specs/SPRAWL_RELAY_TECH_SPEC_V1.md section 5, Relay Session Record.

Observation only. This module does not open a session and does not store one.
It does not import the node runtime or any other sprawl module.
"""

from __future__ import annotations

_MODES = frozenset(("direct", "single_hop", "blind_single_hop"))

_REQUIRED = (
    "relay_session_id",
    "relay_id",
    "destination_node_id",
    "destination_node_url",
    "status",
    "lease_started_at",
    "lease_expires_at",
    "last_activity_at",
)


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _nonempty_str(value: object) -> bool:
    return isinstance(value, str) and value != ""


def check_relay_session(
    *,
    relay_session_id: object,
    relay_id: object,
    destination_node_id: object,
    destination_node_url: object,
    client_mode: object,
    status: object,
    lease_started_at: object,
    lease_expires_at: object,
    last_activity_at: object,
    identity_id: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Read one relay session record. Keyword-only. Nothing is opened or stored."""
    fields = {
        "relay_session_id": relay_session_id,
        "relay_id": relay_id,
        "destination_node_id": destination_node_id,
        "destination_node_url": destination_node_url,
        "status": status,
        "lease_started_at": lease_started_at,
        "lease_expires_at": lease_expires_at,
        "last_activity_at": last_activity_at,
    }
    for name in _REQUIRED:
        if not _nonempty_str(fields[name]):
            raise ObservationError("field_missing")

    if not isinstance(client_mode, str) or client_mode not in _MODES:
        raise ObservationError("bad_mode")

    if client_mode == "blind_single_hop" and bool(identity_id):
        raise ObservationError("identity_visible")

    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "relay_session",
        "readable": True,
        "stored": False,
        "relay_session_id": relay_session_id,
        "relay_id": relay_id,
        "destination_node_id": destination_node_id,
        "client_mode": client_mode,
    }
