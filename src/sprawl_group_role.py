"""Observe one group role. A title is presentation. The owner role stays.

protocol/specs/SPRAWL_GROUPS_AND_ROLE_GOVERNANCE_SPEC_V1.md
sections Roles and Protected Owner Role.

This module writes nothing, keeps no balance, stores no signature, calls no
chain, opens no database, and does not assign a role to a member.
"""

from __future__ import annotations


class RoleError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


OWNER_PERMISSIONS: tuple[str, ...] = (
    "group.admin",
    "group.profile.edit",
    "group.member.add",
    "group.member.remove",
    "group.role.create",
    "group.role.assign",
    "room.create",
    "room.edit",
    "room.delete",
    "portal.create",
    "portal.edit",
    "portal.delete",
)

_OWNER_SET = frozenset(OWNER_PERMISSIONS)
_ACTIONS = frozenset({"observe", "delete", "detach"})


def _refuse(value: object, code: str) -> None:
    if value is True:
        raise RoleError(code)


def _required(value: object) -> str:
    if type(value) is not str or value.strip() == "":
        raise RoleError("id_missing")
    return value


def _text(value: object) -> str:
    if type(value) is str:
        return value
    return ""


def _permissions(permissions: object, *, protected: bool) -> tuple[list[str], bool]:
    if permissions is None:
        if protected:
            return list(OWNER_PERMISSIONS), True
        return [], False
    if type(permissions) not in (list, tuple):
        raise RoleError("owner_permissions")
    seen: list[str] = []
    for item in permissions:
        if type(item) is not str or item.strip() == "":
            raise RoleError("owner_permissions")
        if item not in seen:
            seen.append(item)
    if not protected:
        return seen, False
    have = set(seen)
    if any(key not in have for key in OWNER_PERMISSIONS):
        raise RoleError("owner_permissions")
    extras = [item for item in seen if item not in _OWNER_SET]
    return list(OWNER_PERMISSIONS) + extras, True


def check_role(
    *,
    role_id: object = None,
    group_id: object = None,
    role_key: object = None,
    action: object = "observe",
    protected: bool = False,
    permissions: object = None,
    title: object = "",
    display_name: object = "",
    title_grants_permission: bool = False,
    second_group: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
    created_at: object = None,
    updated_at: object = None,
) -> dict[str, object]:
    """Read one role. Nothing is stored. A protected owner role is not removed."""
    role = _required(role_id)
    group = _required(group_id)
    key = _required(role_key)
    if type(action) is not str or action not in _ACTIONS:
        raise RoleError("bad_action")
    _refuse(second_group, "one_group")
    _refuse(title_grants_permission, "title_is_permission")
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "writes_balance")
    _refuse(routes_sol, "routes_sol")
    is_owner = protected is True
    if is_owner and action in ("delete", "detach"):
        raise RoleError("owner_protected")
    listed, complete = _permissions(permissions, protected=is_owner)
    return {
        "kind": "role",
        "role_id": role,
        "group_id": group,
        "role_key": key,
        "display_name": _text(display_name),
        "title": _text(title),
        "protected": is_owner,
        "action": action,
        "permissions": listed,
        "owner_permissions_complete": complete,
        "title_is_permission": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "would_delete": action == "delete",
        "would_detach": action == "detach",
        "removed": False,
        "created_at": created_at,
        "updated_at": updated_at,
    }
