from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_stack as stack


OWNER = "owner-1"


def _split(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": "item-1",
        "new_item_id": "item-2",
        "definition_id": "def-token",
        "owner_subject_id": OWNER,
        "is_fungible": True,
        "quantity": 5,
        "left": 2,
        "right": 3,
        "definition_type": "service_token",
    }
    payload.update(overrides)
    return stack.check_stack_split(**payload)


def _merge(**overrides: object) -> dict[str, object]:
    payload = {
        "kept_item_id": "item-1",
        "consumed_item_id": "item-2",
        "definition_id": "def-ore",
        "other_definition_id": "def-ore",
        "owner_subject_id": OWNER,
        "other_owner_subject_id": OWNER,
        "location_type": "inventory",
        "location_ref": "inv-owner-1",
        "other_location_type": "inventory",
        "other_location_ref": "inv-owner-1",
        "is_fungible": True,
        "other_is_fungible": True,
        "quantity": 4,
        "other_quantity": 6,
    }
    payload.update(overrides)
    return stack.check_stack_merge(**payload)


def _split_refuses(code: str, **overrides: object) -> None:
    try:
        _split(**overrides)
    except stack.ItemStackError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _merge_refuses(code: str, **overrides: object) -> None:
    try:
        _merge(**overrides)
    except stack.ItemStackError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_split_refuses_missing_ids() -> None:
    _split_refuses("id_missing", item_id="")
    _split_refuses("id_missing", new_item_id="")
    _split_refuses("id_missing", definition_id="")
    _split_refuses("id_missing", owner_subject_id="")
    _split_refuses("id_missing", definition_type="")
    _split_refuses("id_missing", item_id=None)
    _split_refuses("id_missing", new_item_id=None)


def test_split_refuses_same_item() -> None:
    _split_refuses("same_item", new_item_id="item-1")


def test_split_refuses_not_fungible() -> None:
    _split_refuses("not_fungible", is_fungible=False)


def test_non_fungible_never_reaches_the_split() -> None:
    _split_refuses("not_fungible", is_fungible=False, quantity=1, left=1, right=1)
    _split_refuses("not_fungible", is_fungible=False, quantity=4, left=2, right=2)


def test_split_refuses_bad_fungible() -> None:
    _split_refuses("bad_fungible", is_fungible="true")
    _split_refuses("bad_fungible", is_fungible=1)
    _split_refuses("bad_fungible", is_fungible=None)


def test_split_refuses_bad_split() -> None:
    _split_refuses("bad_split", quantity="5")
    _split_refuses("bad_split", left="2")
    _split_refuses("bad_split", right=3.0)
    _split_refuses("bad_split", left=0, right=5, quantity=5)
    _split_refuses("bad_split", left=5, right=0, quantity=5)
    _split_refuses("bad_split", left=2, right=2, quantity=5)
    _split_refuses("bad_split", left=True, right=4, quantity=5)
    _split_refuses("bad_split", quantity=True, left=1, right=1)


def test_quantity_one_cannot_split() -> None:
    _split_refuses("bad_split", quantity=1, left=1, right=0)
    _split_refuses("bad_split", quantity=1, left=0, right=1)
    _split_refuses("bad_split", quantity=1, left=1, right=1)


def test_service_token_split_is_not_a_balance() -> None:
    split = _split()
    assert split == {
        "kind": "quantity_split",
        "event": "item.quantity_split",
        "item_id": "item-1",
        "new_item_id": "item-2",
        "definition_id": "def-token",
        "owner_subject_id": OWNER,
        "definition_type": "service_token",
        "quantity": 5,
        "left": 2,
        "right": 3,
        "credit_is_balance": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert split["definition_id"] == "def-token"
    assert split["owner_subject_id"] == OWNER
    assert "signature" not in split
    assert "balance" not in split


def test_merge_refuses_not_fungible() -> None:
    _merge_refuses("not_fungible", is_fungible=False)
    _merge_refuses("not_fungible", other_is_fungible=False)
    _merge_refuses("not_fungible", is_fungible=False, other_is_fungible=False)
    _merge_refuses("not_fungible", is_fungible=1)
    _merge_refuses("not_fungible", other_is_fungible="true")
    _merge_refuses("not_fungible", is_fungible=None)


def test_merge_refuses_definition_mismatch() -> None:
    _merge_refuses("definition_mismatch", other_definition_id="def-other")


def test_merge_refuses_owner_mismatch() -> None:
    _merge_refuses("owner_mismatch", other_owner_subject_id="owner-2")


def test_merge_refuses_location_mismatch() -> None:
    _merge_refuses("location_mismatch", other_location_type="container")
    _merge_refuses("location_mismatch", other_location_ref="inv-other")
    _merge_refuses(
        "location_mismatch",
        other_location_type="booth",
        other_location_ref="booth-1",
    )


def test_merge_refuses_quantity_low() -> None:
    _merge_refuses("quantity_low", quantity=0)
    _merge_refuses("quantity_low", other_quantity=0)
    _merge_refuses("quantity_low", quantity=-3)
    _merge_refuses("quantity_low", other_quantity=-1)
    _merge_refuses("quantity_low", quantity="4")
    _merge_refuses("quantity_low", other_quantity=6.0)
    _merge_refuses("quantity_low", quantity=True)


def test_merge_refuses_missing_or_same_ids() -> None:
    _merge_refuses("id_missing", kept_item_id="")
    _merge_refuses("id_missing", consumed_item_id="")
    _merge_refuses("id_missing", kept_item_id=None)
    _merge_refuses("id_missing", consumed_item_id=None)
    _merge_refuses("same_item", consumed_item_id="item-1")


def test_merge_sums_quantity_and_keeps_the_survivor() -> None:
    merged = _merge()
    assert merged == {
        "kind": "quantity_merge",
        "event": "item.quantity_merged",
        "kept_item_id": "item-1",
        "consumed_item_id": "item-2",
        "definition_id": "def-ore",
        "owner_subject_id": OWNER,
        "location_type": "inventory",
        "location_ref": "inv-owner-1",
        "quantity": 10,
        "consumed_kept": True,
        "credit_is_balance": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert merged["kept_item_id"] == "item-1"
    assert merged["quantity"] == 4 + 6
    assert "signature" not in merged
    assert "balance" not in merged
