"""Observe protocol envelope message kinds.

protocol/specs/SPRAWL_PROTOCOL_ENVELOPE_SPEC_V1.md section 3.
Observation only. Writes nothing, stores nothing, calls no Solana,
keeps no balance, and does not import the node runtime or any other sprawl module.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_V1_KINDS = frozenset({
    "chat",
    "system",
    "summary",
    "artifact_note",
    "direct_message",
    "request_lock",
    "release_lock",
    "locked_by",
})

_FUTURE_KINDS = frozenset({
    "zmap",
    "essence_ref",
    "transaction",
    "movement",
    "object_update",
    "telemetry_sample",
    "prediction",
    "reconciliation",
    "fault",
})


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ObservationError(code)


def check_message_kind(
    *,
    message_kind: str,
    deliver: bool = True,
    subscribed: bool = True,
    infinite_backlog: bool = False,
    throttled: bool = False,
    server_balance: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one envelope message kind. Nothing is stored."""
    if type(message_kind) is not str or message_kind == "":
        raise ObservationError("field_missing")
    _refuse_when_true(infinite_backlog, "infinite_backlog")
    _refuse_when_true(server_balance, "server_balance")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    if deliver is True and subscribed is not True:
        raise ObservationError("not_subscribed")

    v1 = message_kind in _V1_KINDS
    future = message_kind in _FUTURE_KINDS
    known = v1 or future
    delivered = deliver is True and known and subscribed is True
    return {
        "kind": "message_kind",
        "readable": True,
        "stored": False,
        "message_kind": message_kind,
        "v1": v1,
        "future": future,
        "ignorable": not v1,
        "cross_node_required": False,
        "delivered": delivered,
        "throttled": throttled is True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
