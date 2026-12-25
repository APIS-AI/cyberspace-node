"""Observe signal.unsubscribe.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md sections 7.4 and 14.1.
A resident session may remove one subscription by id. The removal is
for cleanup, a permission change, or a graceful disable. A one-shot
session is unsupported_op. This check does not remove the subscription.
It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_REASONS = frozenset({"cleanup", "permission_change", "disable"})


def _present_id(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ObservationError(code)
    return value


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def _reason(value: object) -> str:
    if type(value) is not str or value not in _REASONS:
        raise ObservationError("bad_reason")
    return value


def check_plugin_unsubscribe(
    *,
    plugin_id: str,
    subscription_id: str,
    resident: bool,
    reason: str,
    removes: bool = False,
    joins: bool = False,
    stores: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one resident removal. The subscription stays."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    subscription = _present_id(subscription_id, "subscription_id_missing")
    if _bool(resident, "resident") is not True:
        raise ObservationError("unsupported_op")
    named = _reason(reason)
    _refuse(removes, "removes", "does_not_remove")
    _refuse(joins, "joins", "does_not_join")
    _refuse(stores, "stores", "does_not_store")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_unsubscribe",
        "readable": True,
        "stored": False,
        "joins": False,
        "removed": False,
        "resident": True,
        "plugin_id": plugin,
        "subscription_id": subscription,
        "reason": named,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
