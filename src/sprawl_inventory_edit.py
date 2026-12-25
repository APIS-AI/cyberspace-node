"""Observe one edit of an inventory entry's content hash.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 5.2.
An edit that yields the same hash leaves the pointer. An edit that yields a
different hash stores a new body and moves only that entry onto it. Other
copies keep the old hash. Edit stops when the plugin is off. This check does
not edit. It writes nothing, stores nothing, calls no Solana, and keeps no
balance.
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


def _refuse_when_true(value: object, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(code)
    if value is True:
        raise ObservationError(code)


def check_inventory_edit(
    *,
    plugin_id: str,
    entry_id: str,
    other_entry_id: str,
    prior_hash: str,
    next_hash: str,
    other_hash: str,
    pointer_moved: bool,
    new_body: bool,
    plugin_on: bool,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one edit. Other copies keep the hash they had."""
    plugin = _present_id(plugin_id)
    entry = _present_id(entry_id)
    other = _present_id(other_entry_id)
    prior = _present_id(prior_hash)
    nxt = _present_id(next_hash)
    kept = _present_id(other_hash)
    moved = _flag(pointer_moved, "pointer_stays")
    fresh = _flag(new_body, "new_body")
    if plugin_on is not True:
        raise ObservationError("plugin_off")
    if other == entry:
        raise ObservationError("other_copy")
    if kept != prior:
        raise ObservationError("others_keep_the_hash")
    same = prior == nxt
    if same:
        if moved:
            raise ObservationError("pointer_stays")
        if fresh:
            raise ObservationError("no_new_body")
    else:
        if not moved:
            raise ObservationError("entry_moves")
        if not fresh:
            raise ObservationError("new_body")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "inventory_edit",
        "readable": True,
        "stored": False,
        "joins": False,
        "plugin_on": True,
        "pointer_moved": not same,
        "new_body": not same,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "plugin_id": plugin,
        "entry_id": entry,
        "other_entry_id": other,
        "prior_hash": prior,
        "next_hash": nxt,
        "other_hash": kept,
    }
