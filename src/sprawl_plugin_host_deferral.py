"""Observe one deferral from the host API.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md sections 1 and 12.
Reputation, marketplace economics, cross-node federation, a plugin
relay, mandatory ALH, full ghosting, and upgrade rollback are not V1.
Marketplace economics are not an internal balance and not a later
payment ledger. PoA is not a balance. This check does not implement
the deferral. It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ITEMS = frozenset(
    {
        "poa_reputation",
        "marketplace_economics",
        "cross_node_federation",
        "plugin_relay_transport",
        "mandatory_alh",
        "full_ghosting",
        "upgrade_rollback",
    }
)


def _bool(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _refuse(value: object, field: str, code: str) -> None:
    if _bool(value, field) is True:
        raise ObservationError(code)


def check_plugin_host_deferral(
    *,
    item: str,
    implements: bool = False,
    balance: bool = False,
    later_payment: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one deferral. It stays out of V1."""
    if type(item) is not str or item not in _ITEMS:
        raise ObservationError("bad_item")
    _refuse(implements, "implements", "deferred")
    _refuse(balance, "balance", "not_a_balance")
    _refuse(later_payment, "later_payment", "not_a_ledger")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_host_deferral",
        "readable": True,
        "stored": False,
        "deferred": True,
        "v1": False,
        "balance": False,
        "item": item,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
