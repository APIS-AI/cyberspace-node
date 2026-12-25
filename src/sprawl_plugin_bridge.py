"""Observe the reference host bridge.

protocol/specs/SPRAWL_PLUGIN_HOST_API_V1.md section 5.
The reference model isolates the plugin process and carries JSON
envelopes over a narrow bridge. The reference path is subprocess
stdio. The host owns the sandbox, permission gating, signal routing,
and action execution. The plugin owns its logic, its local state, and
its behavior inside the granted surface. This check does not open a
process. It writes nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_PATH = "subprocess_stdio"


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


def check_plugin_bridge(
    *,
    plugin_id: str,
    path: str,
    isolated: bool,
    json_envelopes: bool,
    narrow: bool,
    host_owns: bool,
    plugin_owns: bool,
    opens: bool = False,
    plugin_creates_sandbox: bool = False,
    plugin_gates: bool = False,
    plugin_routes: bool = False,
    plugin_executes: bool = False,
    host_owns_logic: bool = False,
    host_owns_state: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read the reference bridge. No process is started."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    if type(path) is not str or path == "" or path != _PATH:
        raise ObservationError("bad_path")
    _require(isolated, "isolated", "not_isolated")
    _require(json_envelopes, "json_envelopes", "not_json")
    _require(narrow, "narrow", "not_narrow")
    _require(host_owns, "host_owns", "host_owns")
    _require(plugin_owns, "plugin_owns", "plugin_owns")
    _refuse(opens, "opens", "does_not_open")
    _refuse(plugin_creates_sandbox, "plugin_creates_sandbox", "host_owns")
    _refuse(plugin_gates, "plugin_gates", "host_owns")
    _refuse(plugin_routes, "plugin_routes", "host_owns")
    _refuse(plugin_executes, "plugin_executes", "host_owns")
    _refuse(host_owns_logic, "host_owns_logic", "plugin_owns")
    _refuse(host_owns_state, "host_owns_state", "plugin_owns")
    _refuse(joins, "joins", "does_not_join")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_bridge",
        "readable": True,
        "stored": False,
        "joins": False,
        "opens": False,
        "plugin_id": plugin,
        "path": _PATH,
        "isolated": True,
        "json_envelopes": True,
        "narrow": True,
        "host_owns": True,
        "plugin_owns": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
