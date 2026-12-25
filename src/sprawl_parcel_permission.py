"""Observe one parcel permission.

protocol/specs/SPRAWL_PARCELS_AND_ROOM_TOPOLOGY_SPEC_V1.md section 6.
Authority is one group role key. Powers stay separate. Owner, group owner,
group admin, node owner, and room.edit do not supply a key. There is no
per-user builder list. This module writes nothing and keeps no balance.
"""

from __future__ import annotations


_ACTION_KEYS = {
    "build": "parcel.build",
    "reshape": "parcel.reshape",
    "delete": "parcel.delete",
    "manage_access": "parcel.manage_access",
    "manage_rental": "parcel.manage_rental",
    "manage_teleport": "parcel.manage_teleport",
    "manage_audio": "parcel.manage_audio",
    "place_object": "parcel.place_object",
    "move_foreign_object": "parcel.move_foreign_object",
    "return_object_to_owner": "parcel.return_object_to_owner",
}

_KEY_COLLECTIONS = (list, tuple, set, frozenset)


class ParcelPermissionError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _refuse_when_true(value: object, code: str) -> None:
    if value is True:
        raise ParcelPermissionError(code)


def check_parcel_permission(
    *,
    action: str,
    role_keys: object,
    direct_user_grant: bool = False,
    actor_is_owner: bool = False,
    actor_is_group_owner: bool = False,
    actor_is_node_owner: bool = False,
    has_room_edit: bool = False,
    has_group_admin: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Require the one role key for this action. Nothing is stored."""
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    _refuse_when_true(direct_user_grant, "direct_grant")
    if type(action) is not str or action not in _ACTION_KEYS:
        raise ParcelPermissionError("bad_action")
    required = _ACTION_KEYS[action]
    # These flags do not supply a key. A present role key is still required.
    _ = (
        actor_is_owner,
        actor_is_group_owner,
        actor_is_node_owner,
        has_room_edit,
        has_group_admin,
    )
    if type(role_keys) not in _KEY_COLLECTIONS or required not in role_keys:
        raise ParcelPermissionError("missing_key")
    return {
        "action": action,
        "key": required,
        "merged": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
