"""Observe a container place, remove, move, or destroy.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 9 and the container lines
in section 14.
A container is an item whose definition_type is container. Items inside it
keep their own owner. Moving the container leaves content records in place.
Destroying the container does not destroy its contents.
This module writes nothing, keeps no balance, and stores no signature.
The caller passes max_nesting_depth. There is no global nesting cap.
"""

from __future__ import annotations


class ItemContainerError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ItemContainerError("id_missing")
    return value


def _chain(value: object) -> list[str]:
    if type(value) is not list:
        raise ItemContainerError("bad_chain")
    chain: list[str] = []
    for entry in value:
        if type(entry) is not str:
            raise ItemContainerError("bad_chain")
        chain.append(entry)
    return chain


def _depth_cap(value: object) -> int:
    if type(value) is not int or value < 1:
        raise ItemContainerError("bad_depth")
    return value


def _room(held_count: object, capacity: object) -> None:
    if capacity is None:
        return
    if type(capacity) is not int or capacity < 0:
        raise ItemContainerError("over_capacity")
    if type(held_count) is not int or held_count < 0:
        raise ItemContainerError("over_capacity")
    if held_count + 1 > capacity:
        raise ItemContainerError("over_capacity")


def _allows(allowed_types: object, item_definition_type: object) -> None:
    if allowed_types is None:
        return
    if type(allowed_types) is not list or item_definition_type not in allowed_types:
        raise ItemContainerError("type_refused")


def check_container_place(
    *,
    item_id: str,
    container_id: str,
    content_owner_id: str,
    container_owner_id: str,
    definition_type: str,
    held_count: int,
    capacity: int | None,
    allowed_types: list[str] | None,
    item_definition_type: str,
    is_locked: bool,
    ancestor_ids: list[str],
    max_nesting_depth: int,
) -> dict[str, object]:
    """Accept one place into a container. The content owner stays the owner passed in."""
    item = _id(item_id)
    container = _id(container_id)
    content_owner = _id(content_owner_id)
    container_owner = _id(container_owner_id)
    if type(definition_type) is not str or definition_type != "container":
        raise ItemContainerError("not_container")
    if is_locked is True:
        raise ItemContainerError("locked")
    if item == container:
        raise ItemContainerError("self_nest")
    chain = _chain(ancestor_ids)
    if container in chain:
        raise ItemContainerError("cycle")
    cap = _depth_cap(max_nesting_depth)
    if len(chain) + 1 > cap:
        raise ItemContainerError("too_deep")
    _room(held_count, capacity)
    _allows(allowed_types, item_definition_type)
    return {
        "kind": "container_place",
        "event": "item.placed_in_container",
        "item_id": item,
        "container_id": container,
        "content_owner_id": content_owner,
        "container_owner_id": container_owner,
        "location_type": "container",
        "location_ref": container,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_container_remove(
    *,
    item_id: str,
    container_id: str,
    content_owner_id: str,
    owner_changed: bool,
) -> dict[str, object]:
    """Accept one removal. Ownership of the content stays where it was."""
    item = _id(item_id)
    container = _id(container_id)
    content_owner = _id(content_owner_id)
    if owner_changed is True:
        raise ItemContainerError("ownership_changed")
    return {
        "kind": "container_remove",
        "event": "item.removed_from_container",
        "item_id": item,
        "container_id": container,
        "content_owner_id": content_owner,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_container_moved(
    *,
    container_id: str,
    rewrite_contents: bool,
) -> dict[str, object]:
    """Accept a container move that leaves each content record where it is."""
    container = _id(container_id)
    if rewrite_contents is True:
        raise ItemContainerError("contents_rewritten")
    return {
        "kind": "container_moved",
        "container_id": container,
        "contents_records_unchanged": True,
        "location_type": "container",
        "location_ref": container,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_container_destroyed(
    *,
    container_id: str,
    destroy_contents: bool,
    next_location: str,
) -> dict[str, object]:
    """Accept a destroy that keeps contents and moves them to unknown or lost."""
    container = _id(container_id)
    if destroy_contents is True:
        raise ItemContainerError("contents_destroyed")
    if type(next_location) is not str or next_location not in ("unknown", "lost"):
        raise ItemContainerError("bad_location")
    return {
        "kind": "container_destroyed",
        "container_id": container,
        "contents_exist": True,
        "contents_location": next_location,
        "holds_sol": False,
        "writes_balance": False,
    }
