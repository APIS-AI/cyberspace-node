"""Observe a copy and a drag of one inventory entry.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 5.2.
A copy with the copy permission is a new row pointing at the same hash.
A drag changes the folder and does not need the copy permission. Neither
lands in the skeleton folder. This check does not copy and it does not move.
It writes nothing, stores nothing, calls no Solana, and keeps no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = ("copy", "drag")


def _present_id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("id_missing")
    return value


def _folder(value: object) -> str:
    folder = _present_id(value)
    if folder == "object":
        raise ObservationError("skeleton_holds_no_items")
    return folder


def _permissions(value: object) -> list[str]:
    if type(value) is not list:
        raise ObservationError("bad_permissions")
    seen: set[str] = set()
    words: list[str] = []
    for item in value:
        if type(item) is not str or item == "" or item in seen:
            raise ObservationError("bad_permissions")
        seen.add(item)
        words.append(item)
    return words


def _refuse_when_true(value: object, code: str) -> None:
    if type(value) is not bool:
        raise ObservationError(code)
    if value is True:
        raise ObservationError(code)


def check_inventory_copy(
    *,
    action: str,
    entry_id: str,
    folder: str,
    destination_folder: str,
    result_entry_id: str,
    content_hash: str,
    result_hash: str,
    permissions: list[str] | None,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one copy or one drag. The hash stays."""
    if type(action) is not str or action not in _ACTIONS:
        raise ObservationError("bad_action")
    entry = _present_id(entry_id)
    source = _folder(folder)
    destination = _folder(destination_folder)
    result = _present_id(result_entry_id)
    digest = _present_id(content_hash)
    landed = _present_id(result_hash)
    granted = _permissions(permissions)
    if landed != digest:
        raise ObservationError("same_hash")
    if action == "copy":
        if "copy" not in granted:
            raise ObservationError("copy_permission")
        if result == entry:
            raise ObservationError("own_row")
    else:
        if result != entry:
            raise ObservationError("same_entry")
        if destination == source:
            raise ObservationError("folder_changes")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "inventory_copy",
        "readable": True,
        "stored": False,
        "joins": False,
        "needs_copy": action == "copy",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "action": action,
        "entry_id": entry,
        "folder": source,
        "destination_folder": destination,
        "result_entry_id": result,
        "content_hash": digest,
        "permissions": granted,
    }
