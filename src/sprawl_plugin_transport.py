"""Observe the ordinary plugin transport path.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 13.
A plugin uses the normal client and node path by default. Plugin-specific
transport, relay selection, and a dedicated relay are a later platform
layer. An ordinary plugin does not assume them. This check does not open
a socket, does not select a relay, and does not stand that layer up.
It writes nothing, stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PATH = "client_node"
_NAMED = {
    "plugin_specific": "plugin_specific",
    "relay_selection": "selects_relay",
    "dedicated_relay": "dedicated_relay",
}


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


def _path(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("bad_path")
    named = _NAMED.get(value)
    if named is not None:
        raise ObservationError(named)
    if value != _PATH:
        raise ObservationError("bad_path")
    return value


def check_plugin_transport(
    *,
    plugin_id: str,
    path: str,
    ordinary: bool,
    default_path: bool,
    plugin_specific: bool = False,
    selects_relay: bool = False,
    dedicated_relay: bool = False,
    later_layer: bool = False,
    opens: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one ordinary path. Nothing is opened and no relay is selected."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    chosen = _path(path)
    _require(ordinary, "ordinary", "not_ordinary")
    _require(default_path, "default_path", "not_the_default")
    _refuse(plugin_specific, "plugin_specific", "plugin_specific")
    _refuse(selects_relay, "selects_relay", "selects_relay")
    _refuse(dedicated_relay, "dedicated_relay", "dedicated_relay")
    _refuse(later_layer, "later_layer", "later_layer")
    _refuse(opens, "opens", "does_not_open")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_transport",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "opens": False,
        "plugin_id": plugin,
        "path": chosen,
        "ordinary": True,
        "default_path": True,
        "plugin_specific": False,
        "selects_relay": False,
        "dedicated_relay": False,
        "later_layer": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
