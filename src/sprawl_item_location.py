"""Observe where an item sits. Ownership stays where it is.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md sections 8, 12.4, and 12.5.
A location change, a node spawn, and a node return are possession only.
This module keeps no balance and stores no signature. It writes nothing.
"""

from __future__ import annotations


class ItemLocationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_LOCATIONS = frozenset(
    {
        "avatar_inventory",
        "room_environment",
        "container",
        "vault",
        "booth",
        "in_transit",
        "bridge_escrow",
        "unknown",
        "lost",
    }
)

_SPAWN_TARGETS = frozenset({"room_environment", "booth"})

_RETURN_MODES = frozenset({"return_one", "return_all", "return_all_by_owner"})

_RETURN_ROLES = frozenset({"owner", "node_operator", "return_permission"})


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ItemLocationError("id_missing")
    return value


def _text(value: object, code: str) -> str:
    if type(value) is not str or value == "":
        raise ItemLocationError(code)
    return value


def _choice(value: object, allowed: frozenset[str], code: str) -> str:
    if type(value) is not str or value not in allowed:
        raise ItemLocationError(code)
    return value


def _false_change(value: object) -> None:
    if type(value) is not bool or value:
        raise ItemLocationError("ownership_changed")


def _blocks(lifecycle: object, actor_is_owner: object) -> None:
    if lifecycle == "wrapped_external":
        raise ItemLocationError("wrapped")
    if lifecycle == "quarantined":
        raise ItemLocationError("quarantined")
    if lifecycle == "suspended" and actor_is_owner is not True:
        raise ItemLocationError("suspended")


def check_location_change(
    *,
    item_id: str,
    owner_subject_id: str,
    to_location_type: str,
    location_ref: str,
    owner_changed: bool,
    lifecycle: str,
    actor_is_owner: bool,
) -> dict[str, object]:
    """Accept one location change. The returned owner is the owner passed in."""
    item = _id(item_id)
    owner = _id(owner_subject_id)
    place_type = _choice(to_location_type, _LOCATIONS, "bad_location")
    if place_type == "unknown":
        if type(location_ref) is not str:
            raise ItemLocationError("ref_missing")
        place = location_ref
    else:
        place = _text(location_ref, "ref_missing")
    _false_change(owner_changed)
    _blocks(lifecycle, actor_is_owner)
    return {
        "kind": "location_change",
        "event": "item.possession_changed",
        "item_id": item,
        "owner_subject_id": owner,
        "location_type": place_type,
        "location_ref": place,
        "lifecycle": lifecycle,
        "actor_is_owner": actor_is_owner is True,
        "owner_changed": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_node_spawn(
    *,
    item_id: str,
    owner_subject_id: str,
    actor_subject_id: str,
    to_location_type: str,
    location_ref: str,
    actor_is_owner: bool,
    has_permission: bool,
    lifecycle: str,
) -> dict[str, object]:
    """Place an item in a node-visible location. Possession is not permission."""
    item = _id(item_id)
    owner = _id(owner_subject_id)
    actor = _id(actor_subject_id)
    place_type = _choice(to_location_type, _SPAWN_TARGETS, "not_spawn_target")
    place = _text(location_ref, "ref_missing")
    if actor_is_owner is not True and has_permission is not True:
        raise ItemLocationError("spawn_denied")
    _blocks(lifecycle, actor_is_owner)
    return {
        "kind": "node_spawn",
        "event": "item.spawned_in_node",
        "item_id": item,
        "owner_subject_id": owner,
        "actor_subject_id": actor,
        "location_type": place_type,
        "location_ref": place,
        "lifecycle": lifecycle,
        "actor_is_owner": actor_is_owner is True,
        "has_permission": has_permission is True,
        "owner_changed": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_node_return(
    *,
    item_id: str,
    owner_subject_id: str,
    mode: str,
    actor_role: str,
    location_ref: str,
    owner_filter: str = "",
) -> dict[str, object]:
    """Return possession to the owner's avatar inventory. Ownership stays."""
    item = _id(item_id)
    owner = _id(owner_subject_id)
    chosen = _choice(mode, _RETURN_MODES, "bad_mode")
    role = _choice(actor_role, _RETURN_ROLES, "return_denied")
    if type(location_ref) is not str or location_ref != owner:
        raise ItemLocationError("bad_target")
    if chosen == "return_all_by_owner" and (
        type(owner_filter) is not str or owner_filter == ""
    ):
        raise ItemLocationError("filter_missing")
    if type(owner_filter) is not str:
        owner_filter = ""
    if chosen == "return_one":
        event = "item.returned_to_owner"
    else:
        event = "item.return_batch"
    return {
        "kind": "node_return",
        "event": event,
        "item_id": item,
        "owner_subject_id": owner,
        "mode": chosen,
        "actor_role": role,
        "location_type": "avatar_inventory",
        "location_ref": location_ref,
        "owner_filter": owner_filter,
        "owner_changed": False,
        "holds_sol": False,
        "writes_balance": False,
    }
