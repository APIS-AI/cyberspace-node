"""Observe one create from an inventory plugin template.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 5.2.
Create stamps one new entry in the named folder from that template. The entry
is its own row. The bytes are stored once, under the hash. A second new item
of the same type points at that hash. A body named by the caller is not the
template. The skeleton folder holds no items. This check does not stamp. It
writes nothing, stores nothing, calls no Solana, and keeps no balance.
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


def _folder(value: object) -> str:
    folder = _present_id(value)
    if folder == "object":
        raise ObservationError("skeleton_holds_no_items")
    return folder


def _refuse_when_true(value: object, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(code)
    if value is True:
        raise ObservationError(code)


def check_inventory_stamp(
    *,
    plugin_id: str,
    definition_id: str,
    folder: str,
    entry_id: str,
    second_entry_id: str,
    content_hash: str,
    second_hash: str,
    plugin_on: bool,
    caller_body: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one stamp. Both entries point at the template hash."""
    plugin = _present_id(plugin_id)
    definition = _present_id(definition_id)
    named = _folder(folder)
    entry = _present_id(entry_id)
    second = _present_id(second_entry_id)
    digest = _present_id(content_hash)
    again = _present_id(second_hash)
    if plugin_on is not True:
        raise ObservationError("plugin_off")
    _refuse_when_true(caller_body, "not_the_template")
    if second == entry:
        raise ObservationError("own_row")
    if again != digest:
        raise ObservationError("same_hash")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "inventory_stamp",
        "readable": True,
        "stored": False,
        "joins": False,
        "plugin_on": True,
        "caller_body": False,
        "bytes_once": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "plugin_id": plugin,
        "definition_id": definition,
        "folder": named,
        "entry_id": entry,
        "second_entry_id": second,
        "content_hash": digest,
    }
