"""Observe the narrow V1 summary.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 13.
The summary lists eight lines. Those lines are the checks in sections
4 through 12. The summary does not add a surface, and it does not carry
the rest of Cyberspace. A line outside the eight is not in the summary.
This check does not add a surface. It writes nothing, calls no Solana,
and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ITEMS = (
    "scoped signal subscriptions",
    "buffered event intake",
    "inspect surfaces",
    "declared action execution",
    "plugin-local storage",
    "explicit permissions",
    "trust-tier visibility",
    "lifecycle and termination events",
)


def _flag(value: object, field: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(field)
    return value


def _item(value: object) -> str:
    if type(value) is not str or value == "" or value.strip() != value:
        raise ObservationError("bad_item")
    if value not in _ITEMS:
        raise ObservationError("not_in_summary")
    return value


def check_plugin_host_summary(
    *,
    item: str,
    adds_surface: bool = False,
    carries_future: bool = False,
    denies_narrow: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one summary line. No surface is added."""
    named = _item(item)
    added = _flag(adds_surface, "adds_surface")
    future = _flag(carries_future, "carries_future")
    denied = _flag(denies_narrow, "denies_narrow")
    joined = _flag(joins, "joins")
    sol = _flag(holds_sol, "holds_sol")
    balance = _flag(writes_balance, "writes_balance")
    routed = _flag(routes_sol, "routes_sol")
    if added:
        raise ObservationError("does_not_add")
    if future:
        raise ObservationError("not_the_future")
    if denied:
        raise ObservationError("is_narrow")
    if joined:
        raise ObservationError("does_not_join")
    if sol:
        raise ObservationError("holds_sol")
    if balance:
        raise ObservationError("writes_balance")
    if routed:
        raise ObservationError("routes_sol")
    return {
        "kind": "plugin_host_summary",
        "readable": True,
        "stored": False,
        "joins": False,
        "narrow": True,
        "adds_surface": False,
        "future": False,
        "item": named,
        "items": _ITEMS,
        "sections": "4-12",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
