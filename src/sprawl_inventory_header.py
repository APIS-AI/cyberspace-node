"""Observe one inventory entry header.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 5.2.
The reply is the header: id, folder, name, permissions, definition id,
plugin id, and content hash. The template body stays out of that reply and
out of the skeleton. The skeleton folder is object. It contains no items.
A personal folder is not part of the skeleton. This check does not read a
body. It writes nothing, stores nothing, calls no Solana, and keeps no balance.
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


def check_inventory_header(
    *,
    entry_id: str,
    folder: str,
    name: str,
    permissions: list[str] | None,
    definition_id: str,
    plugin_id: str,
    content_hash: str,
    skeleton_folder: str,
    skeleton_count: int,
    personal_folder: str,
    includes_body: bool = False,
    personal_in_skeleton: bool = False,
    joins: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Read one header. The body stays out."""
    entry = _present_id(entry_id)
    named = _present_id(folder)
    label = _present_id(name)
    granted = _permissions(permissions)
    definition = _present_id(definition_id)
    plugin = _present_id(plugin_id)
    digest = _present_id(content_hash)
    skeleton = _present_id(skeleton_folder)
    personal = _present_id(personal_folder)
    if named == "object":
        raise ObservationError("skeleton_holds_no_items")
    if skeleton != "object":
        raise ObservationError("skeleton_folder")
    if type(skeleton_count) is not int or skeleton_count != 0:
        raise ObservationError("empty_skeleton")
    if personal == "object" or personal_in_skeleton is True:
        raise ObservationError("not_in_the_skeleton")
    if type(personal_in_skeleton) is not bool:
        raise ObservationError("not_in_the_skeleton")
    _refuse_when_true(includes_body, "body_stays_out")
    _refuse_when_true(joins, "does_not_join")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "inventory_header",
        "readable": True,
        "stored": False,
        "joins": False,
        "includes_body": False,
        "personal_in_skeleton": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "entry_id": entry,
        "folder": named,
        "name": label,
        "permissions": granted,
        "definition_id": definition,
        "plugin_id": plugin,
        "content_hash": digest,
        "skeleton_folder": "object",
        "skeleton_count": 0,
        "personal_folder": personal,
    }
