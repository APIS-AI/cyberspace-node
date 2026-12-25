"""Observe one host-API signal name.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 7.3.1.
A name is explicit and namespaced: one dot, and both sides are a
lowercase token. The five names in that section are examples. They are
not the catalog. The named set stays in
protocol/specs/SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md and
node/sprawl_plugin_signal_catalog.py. This document is the subscription
model. It is not the long-term signal universe. The check does not
subscribe and does not add a name. It writes nothing, calls no Solana,
and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_EXAMPLES = (
    "room.on_join_request",
    "room.on_message",
    "room.on_policy_change",
    "object.on_state_change",
    "object.on_position_change",
)
_CATALOG = "SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md"


def _refuse(value: object, field: str, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(field)
    if value is True:
        raise ObservationError(code)


def _token(value: str) -> bool:
    if value == "" or not ("a" <= value[0] <= "z"):
        return False
    return all(("a" <= char <= "z") or char.isdigit() or char == "_" for char in value)


def _name(signal: object) -> str:
    if type(signal) is not str or signal == "" or any(char.isspace() for char in signal):
        raise ObservationError("not_explicit")
    parts = signal.split(".")
    if len(parts) != 2 or parts[0] == "" or parts[1] == "":
        raise ObservationError("not_namespaced")
    if not _token(parts[0]) or not _token(parts[1]):
        raise ObservationError("not_explicit")
    return signal


def check_plugin_signal_naming(
    *,
    signal: str,
    owns_catalog: bool = False,
    examples_are_catalog: bool = False,
    defines_universe: bool = False,
    denies_model: bool = False,
    adds_name: bool = False,
    subscribes: bool = False,
    freezes: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one name. The catalog is not decided here."""
    named = _name(signal)
    _refuse(owns_catalog, "owns_catalog", "catalog_elsewhere")
    _refuse(examples_are_catalog, "examples_are_catalog", "examples_are_not_catalog")
    _refuse(defines_universe, "defines_universe", "not_the_universe")
    _refuse(denies_model, "denies_model", "subscription_model")
    _refuse(adds_name, "adds_name", "does_not_add")
    _refuse(subscribes, "subscribes", "does_not_subscribe")
    _refuse(freezes, "freezes", "does_not_freeze")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_signal_naming",
        "readable": True,
        "stored": False,
        "joins": False,
        "subscribed": False,
        "explicit": True,
        "namespaced": True,
        "signal": named,
        "example": named in _EXAMPLES,
        "examples": _EXAMPLES,
        "examples_complete": False,
        "catalog": _CATALOG,
        "catalog_here": False,
        "model": "subscription",
        "universe": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
