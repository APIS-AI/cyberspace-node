"""Observe a fungible stack split or merge.

protocol/specs/SPRAWL_INVENTORY_SPEC_V1.md section 10.
A service_token quantity is access or credit for a service. That credit is
not a server balance. This module keeps no balance, stores no
signature, and writes nothing.
"""

from __future__ import annotations


class ItemStackError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _id(value: object) -> str:
    if type(value) is not str or value == "":
        raise ItemStackError("id_missing")
    return value


def _part(value: object) -> int:
    if type(value) is not int or value < 1:
        raise ItemStackError("bad_split")
    return value


def _stack_qty(value: object) -> int:
    if type(value) is not int or value < 1:
        raise ItemStackError("quantity_low")
    return value


def check_stack_split(
    *,
    item_id: str,
    new_item_id: str,
    definition_id: str,
    owner_subject_id: str,
    is_fungible: bool,
    quantity: int,
    left: int,
    right: int,
    definition_type: str,
) -> dict[str, object]:
    """Accept one fungible split. The owner and definition stay as passed in."""
    item = _id(item_id)
    created = _id(new_item_id)
    definition = _id(definition_id)
    owner = _id(owner_subject_id)
    kind = _id(definition_type)
    if created == item:
        raise ItemStackError("same_item")
    if type(is_fungible) is not bool:
        raise ItemStackError("bad_fungible")
    if is_fungible is False:
        raise ItemStackError("not_fungible")
    if type(quantity) is not int:
        raise ItemStackError("bad_split")
    kept = _part(left)
    moved = _part(right)
    if kept + moved != quantity:
        raise ItemStackError("bad_split")
    return {
        "kind": "quantity_split",
        "event": "item.quantity_split",
        "item_id": item,
        "new_item_id": created,
        "definition_id": definition,
        "owner_subject_id": owner,
        "definition_type": kind,
        "quantity": quantity,
        "left": kept,
        "right": moved,
        "credit_is_balance": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def check_stack_merge(
    *,
    kept_item_id: str,
    consumed_item_id: str,
    definition_id: str,
    other_definition_id: str,
    owner_subject_id: str,
    other_owner_subject_id: str,
    location_type: str,
    location_ref: str,
    other_location_type: str,
    other_location_ref: str,
    is_fungible: bool,
    other_is_fungible: bool,
    quantity: int,
    other_quantity: int,
) -> dict[str, object]:
    """Accept one fungible merge. The kept item survives with the summed quantity."""
    kept_id = _id(kept_item_id)
    consumed_id = _id(consumed_item_id)
    definition = _id(definition_id)
    other_definition = _id(other_definition_id)
    owner = _id(owner_subject_id)
    other_owner = _id(other_owner_subject_id)
    place_type = _id(location_type)
    place = _id(location_ref)
    other_place_type = _id(other_location_type)
    other_place = _id(other_location_ref)
    if kept_id == consumed_id:
        raise ItemStackError("same_item")
    if is_fungible is not True or other_is_fungible is not True:
        raise ItemStackError("not_fungible")
    if definition != other_definition:
        raise ItemStackError("definition_mismatch")
    if owner != other_owner:
        raise ItemStackError("owner_mismatch")
    if place_type != other_place_type or place != other_place:
        raise ItemStackError("location_mismatch")
    kept_qty = _stack_qty(quantity)
    consumed_qty = _stack_qty(other_quantity)
    return {
        "kind": "quantity_merge",
        "event": "item.quantity_merged",
        "kept_item_id": kept_id,
        "consumed_item_id": consumed_id,
        "definition_id": definition,
        "owner_subject_id": owner,
        "location_type": place_type,
        "location_ref": place,
        "quantity": kept_qty + consumed_qty,
        "consumed_kept": True,
        "credit_is_balance": False,
        "holds_sol": False,
        "writes_balance": False,
    }
