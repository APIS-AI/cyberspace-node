"""Observe a bounded relay lease.

protocol/specs/SPRAWL_RELAY_TECH_SPEC_V1.md section 11.
Relay routing uses a bounded lease, not per-packet relay roulette.
A lease may be opened, renewed, replaced, or closed. Constant relay
rotation is explicitly deferred.

Observation only. This module does not assign a relay and does not
store a lease. It does not import the node runtime or Solana.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = frozenset({"open", "renew", "replace", "close"})


def _require_text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("field_missing")
    return value


def _require_time(value: object) -> int:
    if type(value) is not int:
        raise ObservationError("field_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_relay_lease(
    *,
    relay_session_id: object,
    relay_id: object,
    action: object,
    lease_started_at: object,
    now_at: object,
    lease_expires_at: object = None,
    per_packet: object = False,
    constant_rotation: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Read one bounded relay lease. Keyword-only. Nothing is stored."""
    session_id = _require_text(relay_session_id)
    observed_relay = _require_text(relay_id)
    if type(action) is not str or action not in _ACTIONS:
        raise ObservationError("bad_action")
    started = _require_time(lease_started_at)
    now = _require_time(now_at)
    if lease_expires_at is None:
        raise ObservationError("lease_unbounded")
    expires = _require_time(lease_expires_at)
    if expires <= started:
        raise ObservationError("lease_unbounded")
    if now < started:
        raise ObservationError("lease_not_started")
    if now >= expires:
        raise ObservationError("lease_expired")
    if per_packet is True or constant_rotation is True:
        raise ObservationError("rotation_deferred")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "relay_lease",
        "readable": True,
        "stored": False,
        "action": action,
        "bounded": True,
        "relay_session_id": session_id,
        "relay_id": observed_relay,
    }
