"""Observe when an inventory type plugin may create and edit.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 5.2.
Create and edit are offered only while that plugin is installed and on.
Turning it off or removing it stops both. Entries already stamped stay.
Copy and move stay. The bytes already stored stay readable. The same plugin
id and the same definition id restore create and edit. A different plugin
does not take that definition id. Installed alone does not turn it on.
This check does not install. It writes nothing, stores nothing, calls no
Solana, and keeps no balance.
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


def _flag(value: object, code: str) -> bool:
    if type(value) is not bool:
        raise ObservationError(code)
    return value


def _stay(value: object, code: str) -> None:
    if value is not True:
        raise ObservationError(code)


def _refuse_when_true(value: object, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(code)
    if value is True:
        raise ObservationError(code)


def check_inventory_type_gate(
    *,
    plugin_id: str,
    definition_id: str,
    owner_plugin_id: str,
    installed: bool,
    enabled: bool,
    entries_stay: bool,
    bytes_readable: bool,
    copy_stays: bool,
    move_stays: bool,
    create: bool,
    edit: bool,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one gate. Off stops create and edit. The rows stay."""
    plugin = _present_id(plugin_id)
    definition = _present_id(definition_id)
    owner = _present_id(owner_plugin_id)
    present = _flag(installed, "not_installed")
    turned_on = _flag(enabled, "plugin_off")
    making = _flag(create, "plugin_off")
    changing = _flag(edit, "plugin_off")
    if plugin != owner:
        raise ObservationError("different_plugin")
    if turned_on and not present:
        raise ObservationError("not_installed")
    _stay(entries_stay, "entries_stay")
    _stay(bytes_readable, "bytes_stay")
    _stay(copy_stays, "copy_stays")
    _stay(move_stays, "move_stays")
    available = present and turned_on
    if available:
        if not making or not changing:
            raise ObservationError("not_restored")
    elif making or changing:
        raise ObservationError("plugin_off")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "inventory_type_gate",
        "readable": True,
        "stored": False,
        "joins": False,
        "installed": present,
        "enabled": available,
        "create": available,
        "edit": available,
        "entries_stay": True,
        "bytes_readable": True,
        "copy_stays": True,
        "move_stays": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "plugin_id": plugin,
        "definition_id": definition,
        "owner_plugin_id": owner,
    }
