"""Observe one movement event. A compact card, not a world snapshot.

Observation only. Writes nothing, stores nothing, calls no Solana, and keeps
no balance. This module does not import the node runtime.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_EVENT_KINDS = frozenset(
    {
        "position_changed",
        "room_transition",
        "portal_traversal",
        "move_rejected",
    }
)


def _bool_flag(value: object, code: str, *, bad: bool) -> None:
    if type(value) is not bool or value is bad:
        raise ObservationError(code)


def check_movement_event(
    *,
    event_kind: str,
    reason: str | None = None,
    compact: bool = True,
    snapshot: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Accept one movement event card. Nothing is stored and no balance moves."""
    if type(event_kind) is not str or event_kind not in _EVENT_KINDS:
        raise ObservationError("bad_event")
    if event_kind == "move_rejected" and (type(reason) is not str or reason == ""):
        raise ObservationError("reason_missing")
    _bool_flag(snapshot, "heavy_snapshot", bad=True)
    _bool_flag(compact, "not_compact", bad=False)
    _bool_flag(holds_sol, "holds_sol", bad=True)
    _bool_flag(writes_balance, "writes_balance", bad=True)
    _bool_flag(routes_sol, "routes_sol", bad=True)
    card: dict[str, object] = {
        "kind": "movement_event",
        "event_kind": event_kind,
        "emitted": True,
        "compact": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    if event_kind == "move_rejected":
        card["reason"] = reason
    return card
