"""Observe an item instance at creation and across lifecycle changes.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md sections 6 and 7.
A service_token credit is not a server balance.
This module writes nothing. It keeps no balance and stores no signature.
"""

from __future__ import annotations


class ItemInstanceError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_STATES = frozenset(
    {
        "active",
        "suspended",
        "quarantined",
        "destroyed",
        "wrapped_external",
    }
)

_TRANSITIONS = {
    "active": frozenset({"suspended", "quarantined", "wrapped_external", "destroyed"}),
    "suspended": frozenset({"active", "quarantined", "destroyed"}),
    "quarantined": frozenset({"active", "suspended", "destroyed"}),
    "wrapped_external": frozenset({"active", "destroyed"}),
}


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ItemInstanceError("id_missing")
    return value


def _place(value: object) -> str:
    if type(value) is not str or value == "":
        raise ItemInstanceError("bad_location")
    return value


def _must_true(value: object, code: str) -> None:
    if type(value) is not bool or not value:
        raise ItemInstanceError(code)


def _must_false(value: object, code: str) -> None:
    if type(value) is not bool or value:
        raise ItemInstanceError(code)


def check_item_create(
    *,
    item_id: str,
    definition_id: str,
    owner_subject_id: str,
    possessor_subject_id: str,
    created_by_event_id: str,
    is_fungible: bool,
    quantity: int,
    definition_exists: bool,
    definition_may_mint: bool,
    definition_type: str,
    location_type: str,
    location_ref: str,
) -> dict[str, object]:
    """Accept one new instance. It starts active, with one owner and one possessor."""
    item = _id(item_id)
    definition = _id(definition_id)
    owner = _id(owner_subject_id)
    possessor = _id(possessor_subject_id)
    created_by = _id(created_by_event_id)
    _must_true(definition_exists, "definition_missing")
    _must_true(definition_may_mint, "mint_closed")
    if type(is_fungible) is not bool:
        raise ItemInstanceError("bad_fungible")
    if is_fungible:
        if type(quantity) is not int or quantity < 1:
            raise ItemInstanceError("quantity_low")
    elif type(quantity) is not int or quantity != 1:
        raise ItemInstanceError("quantity_fixed")
    place_type = _place(location_type)
    place = _place(location_ref)
    # A service_token credit is not a server balance. No type writes one.
    credit_is_balance = False
    if definition_type == "service_token":
        credit_is_balance = False
    return {
        "kind": "item_created",
        "event": "item.created",
        "item_id": item,
        "definition_id": definition,
        "owner_subject_id": owner,
        "possessor_subject_id": possessor,
        "created_by_event_id": created_by,
        "is_fungible": is_fungible,
        "quantity": quantity,
        "definition_type": definition_type,
        "location_type": place_type,
        "location_ref": place,
        "lifecycle": "active",
        "one_owner": True,
        "one_possession": True,
        "destroyed_at": None,
        "record_kept": True,
        "holds_sol": False,
        "writes_balance": False,
        "credit_is_balance": credit_is_balance,
    }


def check_item_lifecycle(
    *,
    item_id: str,
    from_state: str,
    to_state: str,
    authorized: bool,
    is_fungible_changed: bool,
    ordinary_transfer: bool,
) -> dict[str, object]:
    """Accept one listed lifecycle pair. The record stays. No balance is written."""
    item = _id(item_id)
    if type(from_state) is not str or from_state not in _STATES:
        raise ItemInstanceError("bad_state")
    if type(to_state) is not str or to_state not in _STATES:
        raise ItemInstanceError("bad_state")
    allowed = _TRANSITIONS.get(from_state)
    if allowed is None or to_state not in allowed:
        raise ItemInstanceError("bad_transition")
    _must_true(authorized, "unauthorized")
    _must_false(is_fungible_changed, "fungible_immutable")
    if from_state == "wrapped_external" and ordinary_transfer is True:
        raise ItemInstanceError("transfer_blocked")
    if to_state == "destroyed":
        event = "item.destroyed"
    else:
        event = "item.status_changed"
    return {
        "kind": "item_lifecycle",
        "event": event,
        "item_id": item,
        "from_state": from_state,
        "to_state": to_state,
        "ordinary_transfer_blocked": to_state == "wrapped_external",
        "record_kept": True,
        "deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
