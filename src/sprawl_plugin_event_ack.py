"""Observe event.ack.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md sections 7.7 and 14.1.
The event id is one the host delivered. Delivery is at-least-once, so
a duplicate is tolerated. The id is there for deduplication and for
the acknowledgment. This check does not acknowledge the event.
It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _require(value: object, field: str, code: str) -> None:
    if _bool(value, field) is not True:
        raise ObservationError(code)


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def check_plugin_event_ack(
    *,
    plugin_id: str,
    event_id: str,
    delivered: bool,
    tolerates_duplicates: bool,
    acks: bool = False,
    rejects_duplicate: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one acknowledgment. The event is not marked handled."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    event = _present_id(event_id, "event_id_missing")
    _require(delivered, "delivered", "not_delivered")
    _require(tolerates_duplicates, "tolerates_duplicates", "tolerate_duplicates")
    _refuse(acks, "acks", "does_not_ack")
    _refuse(rejects_duplicate, "rejects_duplicate", "tolerate_duplicates")
    _refuse(joins, "joins", "does_not_join")
    _refuse(stores, "stores", "does_not_store")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_event_ack",
        "readable": True,
        "stored": False,
        "joins": False,
        "acked": False,
        "at_least_once": True,
        "tolerates_duplicates": True,
        "plugin_id": plugin,
        "event_id": event,
        "delivered": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
