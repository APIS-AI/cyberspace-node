"""Observe the working definition of one plugin.

protocol/specs/SPRAWL_PLUGIN_BOUNDARY_AND_PACKAGING_RULES_V1.md section 1.
A plugin is a self-contained, sandboxed, replaceable capability package
that extends the system only through approved engine surfaces. It extends
the world. It does not quietly mutate the kernel. An idea that proposes a
new primitive is not this definition. This check does not install and does
not sandbox a process. The boundary stays in node/sprawl_plugin_boundary.py.
The sandbox rule stays in node/sprawl_plugin_sandbox_rule.py. It writes
nothing, stores nothing, calls no Solana, and keeps no balance.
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


def check_plugin_definition(
    *,
    plugin_id: str,
    self_contained: bool,
    sandboxed: bool,
    replaceable: bool,
    uses_engine_surface: bool,
    extends_world: bool,
    mutates_kernel: bool = False,
    proposes_primitive: bool = False,
    joins: bool = False,
    installs: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one plugin definition. Nothing is installed."""
    plugin = _present_id(plugin_id, "plugin_id_missing")
    _require(self_contained, "self_contained", "not_self_contained")
    _require(sandboxed, "sandboxed", "not_sandboxed")
    _require(replaceable, "replaceable", "not_replaceable")
    _require(uses_engine_surface, "uses_engine_surface", "not_a_plugin")
    _require(extends_world, "extends_world", "does_not_extend")
    _refuse(mutates_kernel, "mutates_kernel", "mutates_kernel")
    _refuse(proposes_primitive, "proposes_primitive", "names_a_primitive")
    _refuse(joins, "joins", "does_not_join")
    _refuse(installs, "installs", "does_not_install")
    _refuse(holds_sol, "holds_sol", "holds_sol")
    _refuse(writes_balance, "writes_balance", "writes_balance")
    _refuse(routes_sol, "routes_sol", "routes_sol")
    return {
        "kind": "plugin_definition",
        "readable": True,
        "stored": False,
        "joins": False,
        "installs": False,
        "plugin_id": plugin,
        "self_contained": True,
        "sandboxed": True,
        "replaceable": True,
        "uses_engine_surface": True,
        "extends_world": True,
        "mutates_kernel": False,
        "proposes_primitive": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
