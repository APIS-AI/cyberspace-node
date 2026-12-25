"""Observe parcel object returns. Nothing is stored and no SOL moves.

protocol/specs/SPRAWL_PARCELS_AND_ROOM_TOPOLOGY_SPEC_V1.md section 13.
An object-supporting node needs a vault. Objects block parcel deletion.
An owner recovers their own object without the return key. A locked wall
stays, including when that owner asks. Foreign return needs
parcel.return_object_to_owner. Group owner, group.admin, room.edit, and
the node owner do not carry that key. Rental end returns only the renter's
covered non-wall objects. An access change is observed as evaluate, eject,
return, then commit, and the access state is not committed. This module
keeps no balance and writes no rental record.
"""

from __future__ import annotations


class ParcelObjectError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


RETURN_OBJECT_KEY = "parcel.return_object_to_owner"

_ACCESS_STEPS = ("evaluate", "eject", "return", "commit")

_QUIET = {
    "stored": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
    "destroyed": False,
    "orphaned": False,
}


def _refuse(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise ParcelObjectError(code)


def _movement(
    *,
    holds_sol: object,
    writes_balance: object,
    routes_sol: object,
) -> None:
    _refuse(holds_sol, "holds_sol")
    _refuse(writes_balance, "writes_balance")
    _refuse(routes_sol, "routes_sol")


def _observed(**fields: object) -> dict[str, object]:
    result: dict[str, object] = {}
    result.update(fields)
    result.update(_QUIET)
    return result


def check_object_node(
    *,
    supports_objects: bool,
    vault_ready: bool,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Accept a node. Object support without a vault is refused."""
    _movement(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    if supports_objects is True and vault_ready is False:
        raise ParcelObjectError("vault_required")
    return _observed(valid=True)


def check_parcel_delete(
    *,
    object_count: int,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """A parcel that still holds objects is not deleted."""
    _movement(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    if object_count > 0:
        raise ParcelObjectError("objects_remain")
    return _observed(would_delete=True)


def check_owner_pickup(
    *,
    actor_owns: bool,
    object_kind: str,
    walls_locked: bool,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """An owner recovers their object. A locked wall stays put."""
    _movement(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    if object_kind == "wall" and walls_locked is True:
        raise ParcelObjectError("wall_locked")
    if actor_owns is not True:
        raise ParcelObjectError("not_owner")
    return _observed(recovered=True, used_return_key=False)


def check_foreign_return(
    *,
    has_return_key: bool,
    actor_is_group_owner: bool = False,
    has_room_edit: bool = False,
    actor_is_node_owner: bool = False,
    has_group_admin: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Foreign return uses only parcel.return_object_to_owner."""
    _movement(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    # Those roles are accepted and ignored. They do not carry the key.
    if (
        actor_is_group_owner is True
        or has_room_edit is True
        or actor_is_node_owner is True
        or has_group_admin is True
    ) and has_return_key is not True:
        raise ParcelObjectError("missing_key")
    if has_return_key is not True:
        raise ParcelObjectError("missing_key")
    return _observed(
        returned=True,
        return_key=RETURN_OBJECT_KEY,
        used_return_key=True,
    )


def check_rental_end_objects(
    *,
    renter_id: str,
    objects: list[dict[str, object]],
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Return the renter's covered non-wall objects. Walls and others stay."""
    _movement(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    if type(renter_id) is not str or renter_id == "":
        raise ParcelObjectError("missing_renter")
    returned: list[object] = []
    for item in objects:
        if (
            item["owner_id"] == renter_id
            and item["covered"] is True
            and item["kind"] != "wall"
        ):
            returned.append(item["object_id"])
    return _observed(returned_object_ids=returned)


def check_access_change(
    *,
    ejected_user_ids: list[str],
    parcel_owner_id: str,
    tenant_id: str,
    rental_active: bool,
    objects: list[dict[str, object]],
    vault_ready: bool,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Observe an access change. Returns need a vault. Nothing is committed."""
    _movement(holds_sol=holds_sol, writes_balance=writes_balance, routes_sol=routes_sol)
    ejected = set(ejected_user_ids)
    returned: list[object] = []
    for item in objects:
        owner_id = item["owner_id"]
        if owner_id not in ejected:
            continue
        if owner_id == parcel_owner_id:
            continue
        if rental_active is True and owner_id == tenant_id:
            continue
        returned.append(item["object_id"])
    if returned and vault_ready is False:
        raise ParcelObjectError("vault_required")
    return _observed(
        returned_object_ids=returned,
        steps=list(_ACCESS_STEPS),
        committed=False,
    )
