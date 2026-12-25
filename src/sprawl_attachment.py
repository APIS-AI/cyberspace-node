"""Observe an attachment relationship. The attachment is not the payload.

protocol/specs/SPRAWL_ATTACHED_GOODS_AND_LICENSES_SPEC_V1.md
sections 7, 8.2, 15.4, 15.5, and 17.
An attachment links one attached good to one parent item instance.
V1 max depth is 1: a child cannot carry another attachment.
Detachment leaves the good addressable, unless the binding consumes it.
This module keeps no balance, stores no signature, and routes no SOL.
It writes nothing.
"""

from __future__ import annotations


class AttachmentError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


MAX_ATTACHMENT_DEPTH = 1

_STATES = frozenset(
    {
        "active",
        "pending_attach",
        "pending_detach",
        "detached",
        "consumed",
        "suspended",
    }
)

_DETACH_KEEP = frozenset(
    {
        "permanent",
        "owner_detachable",
        "creator_only_detachable",
        "freely_detachable",
        "license_gated_detachable",
        "custody_locked",
    }
)

_EVENTS = {
    "active": "attachment.active",
    "pending_attach": "attachment.pending_attach",
    "pending_detach": "attachment.pending_detach",
    "detached": "attachment.detached",
    "consumed": "attachment.consumed",
    "suspended": "attachment.suspended",
}


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise AttachmentError("id_missing")
    return value


def _money(holds_sol: object, writes_balance: object) -> None:
    if type(holds_sol) is not bool or holds_sol:
        raise AttachmentError("holds_sol")
    if type(writes_balance) is not bool or writes_balance:
        raise AttachmentError("server_balance")


def _quiet() -> dict[str, object]:
    return {
        "kind": "attachment",
        "owner_changed": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "item_deleted": False,
    }


def check_attachment(
    *,
    attachment_id: str,
    parent_asset_ref: str,
    parent_class: str,
    attached_good_id: str,
    attach_point: str,
    attached_at: str,
    local_position: str,
    local_rotation: str,
    local_scale: str,
    attachment_state: str,
    depth: int,
    parent_is_attached_good: bool,
    good_destroyed: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Observe one attachment. Depth 1 only. Nothing is stored."""
    attachment = _id(attachment_id)
    parent = _id(parent_asset_ref)
    good = _id(attached_good_id)
    point = _id(attach_point)
    when = _id(attached_at)
    position = _id(local_position)
    rotation = _id(local_rotation)
    scale = _id(local_scale)
    if parent == good:
        raise AttachmentError("self_attach")
    if type(parent_class) is not str or parent_class != "item_instance":
        raise AttachmentError("bad_parent")
    if type(attachment_state) is not str or attachment_state not in _STATES:
        raise AttachmentError("bad_state")
    if type(depth) is not int or depth != MAX_ATTACHMENT_DEPTH:
        raise AttachmentError("depth_cap")
    if type(parent_is_attached_good) is not bool or parent_is_attached_good:
        raise AttachmentError("depth_cap")
    if type(good_destroyed) is not bool or good_destroyed:
        raise AttachmentError("good_missing")
    _money(holds_sol, writes_balance)
    seen = _quiet()
    seen.update(
        {
            "event": _EVENTS[attachment_state],
            "attachment_id": attachment,
            "parent_asset_ref": parent,
            "parent_class": "item_instance",
            "attached_good_id": good,
            "attach_point": point,
            "attached_at": when,
            "local_position": position,
            "local_rotation": rotation,
            "local_scale": scale,
            "attachment_state": attachment_state,
            "depth": MAX_ATTACHMENT_DEPTH,
            "readable": True,
        }
    )
    return seen


def check_detach(
    *,
    attachment_id: str,
    binding_class: str,
    child_active: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    """Record a completed detach. This does not decide whether detach was allowed.

    A keep binding leaves the good addressable. consumed_on_detach leaves an
    explicit consumed record. An active child blocks removal.
    """
    attachment = _id(attachment_id)
    if type(child_active) is not bool or child_active:
        raise AttachmentError("child_first")
    if binding_class == "consumed_on_detach":
        state = "consumed"
        event = "attachment.consumed"
    elif type(binding_class) is str and binding_class in _DETACH_KEEP:
        state = "detached"
        event = "attachment.detached"
    else:
        raise AttachmentError("bad_binding")
    _money(holds_sol, writes_balance)
    seen = _quiet()
    seen.update(
        {
            "event": event,
            "attachment_id": attachment,
            "binding_class": binding_class,
            "attachment_state": state,
            "readable": True,
        }
    )
    return seen
