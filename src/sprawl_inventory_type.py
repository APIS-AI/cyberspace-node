"""Observe one inventory type as one plugin.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 5.2.
Each inventory type is its own plugin.
The plugin defines the type and the empty template. The core does not ship
a template and does not grow a handler. The plugin stays unbuilt. An
unrecognized label is not rejected. This check does not define the type.
It writes nothing, stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _refuse_when_true(value: object, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(code)
    if value is True:
        raise ObservationError(code)


def check_inventory_type(
    *,
    plugin_id: str,
    definition_id: str,
    label: str,
    core_template: bool = False,
    core_handler: bool = False,
    built: bool = False,
    handles: bool = False,
    template_in_list: bool = False,
    reject_unknown: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one type. The plugin owns it. The core does not."""
    plugin = _present_id(plugin_id)
    definition = _present_id(definition_id)
    name = _present_id(label)
    _refuse_when_true(core_template, "core_ships_no_template")
    _refuse_when_true(core_handler, "not_in_core")
    _refuse_when_true(built, "unbuilt")
    _refuse_when_true(handles, "does_not_handle")
    _refuse_when_true(template_in_list, "template_stays_out")
    _refuse_when_true(reject_unknown, "unknown_stays")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "inventory_type",
        "readable": True,
        "stored": False,
        "joins": False,
        "built": False,
        "handles": False,
        "core_template": False,
        "core_handler": False,
        "template_in_list": False,
        "reject_unknown": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "plugin_id": plugin,
        "definition_id": definition,
        "label": name,
    }
