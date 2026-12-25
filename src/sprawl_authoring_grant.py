"""Observe a room or portal authoring grant.

protocol/specs/SPRAWL_GROUPS_AND_ROLE_GOVERNANCE_SPEC_V1.md
section Room Authoring Permission Rule, including the portal placement rule.

Room topology uses room.create, room.edit, and room.delete.
Portal topology uses portal.create, portal.edit, and portal.delete.
Placing a portal end into a room also needs effective room.edit in the
room that receives that end. portal.create, or possession of a portal,
does not by itself place an end in a room.

room.edit covers move, resize, bounds, chat binding, and map visibility.
room.delete covers archive and complete. This module writes nothing.
It does not store a grant, change geometry, hold SOL, write a balance,
route SOL, or move a rent hold.
"""

from __future__ import annotations


_ACTIONS = frozenset(
    {
        "room.create",
        "room.edit",
        "room.delete",
        "portal.create",
        "portal.edit",
        "portal.delete",
        "portal.place",
    }
)
_EDIT_FIELDS = frozenset(
    {"move", "resize", "bounds", "chat_binding", "map_visibility"}
)
_RETIRE_VALUES = frozenset({"archive", "complete"})
_PLACE_KEYS = frozenset({"portal.create", "portal.edit"})


class AuthoringError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _refuse(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise AuthoringError(code)


def _keys(value: object) -> list[str]:
    if type(value) is not list:
        raise AuthoringError("missing_permission")
    found: list[str] = []
    for item in value:
        if type(item) is not str or item == "":
            raise AuthoringError("missing_permission")
        found.append(item)
    return found


def check_authoring_grant(
    *,
    action: str,
    permissions: list[str],
    field: str | None = None,
    retire: str | None = None,
    receiving_room_edit: bool = False,
    only_possession: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
    moves_hold: bool = False,
) -> dict[str, object]:
    """Accept one authoring grant. Nothing is stored and no value moves."""
    _refuse(moves_hold, "moves_hold")
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "writes_balance")
    _refuse(routes_sol, "routes_sol")
    if type(action) is not str or action not in _ACTIONS:
        raise AuthoringError("bad_action")
    granted = _keys(permissions)
    accepted_field: str | None = None
    accepted_retire: str | None = None
    if action == "room.edit":
        if field is not None:
            if type(field) is not str or field not in _EDIT_FIELDS:
                raise AuthoringError("bad_field")
            accepted_field = field
        if "room.edit" not in granted:
            raise AuthoringError("missing_permission")
    elif action == "room.delete":
        if retire is not None:
            if type(retire) is not str or retire not in _RETIRE_VALUES:
                raise AuthoringError("bad_retire")
            accepted_retire = retire
        if "room.delete" not in granted:
            raise AuthoringError("missing_permission")
    elif action == "portal.place":
        _refuse(only_possession, "possession_insufficient")
        if type(receiving_room_edit) is not bool or not receiving_room_edit:
            raise AuthoringError("needs_room_edit")
        if not _PLACE_KEYS.intersection(granted):
            raise AuthoringError("missing_permission")
    elif action not in granted:
        raise AuthoringError("missing_permission")
    return {
        "kind": "authoring_grant",
        "action": action,
        "field": accepted_field,
        "retire": accepted_retire,
        "stored": False,
        "geometry_changed": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "moves_hold": False,
    }
