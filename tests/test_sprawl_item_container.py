from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_container as container


ITEM = "item-1"
BAG = "bag-1"
CONTENT_OWNER = "owner-content"
CONTAINER_OWNER = "owner-bag"


def _place(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": ITEM,
        "container_id": BAG,
        "content_owner_id": CONTENT_OWNER,
        "container_owner_id": CONTAINER_OWNER,
        "definition_type": "container",
        "held_count": 1,
        "capacity": 2,
        "allowed_types": ["material"],
        "item_definition_type": "material",
        "is_locked": False,
        "ancestor_ids": ["outer-1"],
        "max_nesting_depth": 2,
    }
    payload.update(overrides)
    return container.check_container_place(**payload)


def _remove(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": ITEM,
        "container_id": BAG,
        "content_owner_id": CONTENT_OWNER,
        "owner_changed": False,
    }
    payload.update(overrides)
    return container.check_container_remove(**payload)


def _moved(**overrides: object) -> dict[str, object]:
    payload = {
        "container_id": BAG,
        "rewrite_contents": False,
    }
    payload.update(overrides)
    return container.check_container_moved(**payload)


def _destroyed(**overrides: object) -> dict[str, object]:
    payload = {
        "container_id": BAG,
        "destroy_contents": False,
        "next_location": "lost",
    }
    payload.update(overrides)
    return container.check_container_destroyed(**payload)


def _refuses(call, code: str, **overrides: object) -> None:
    try:
        call(**overrides)
    except container.ItemContainerError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_place_keeps_the_content_owner() -> None:
    placed = _place()
    assert placed == {
        "kind": "container_place",
        "event": "item.placed_in_container",
        "item_id": ITEM,
        "container_id": BAG,
        "content_owner_id": CONTENT_OWNER,
        "container_owner_id": CONTAINER_OWNER,
        "location_type": "container",
        "location_ref": BAG,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert placed["content_owner_id"] != placed["container_owner_id"]
    open_bag = _place(
        held_count=40,
        capacity=None,
        allowed_types=None,
        item_definition_type="document",
        ancestor_ids=[],
        max_nesting_depth=1,
    )
    assert open_bag["content_owner_id"] == CONTENT_OWNER
    assert open_bag["location_type"] == "container"
    assert open_bag["location_ref"] == BAG
    assert open_bag["event"] == "item.placed_in_container"
    assert open_bag["holds_sol"] is False
    assert open_bag["writes_balance"] is False


def test_place_refusals() -> None:
    _refuses(_place, "id_missing", item_id="")
    _refuses(_place, "id_missing", container_id="")
    _refuses(_place, "id_missing", content_owner_id="")
    _refuses(_place, "id_missing", container_owner_id=None)
    _refuses(_place, "not_container", definition_type="material")
    _refuses(_place, "not_container", definition_type="")
    _refuses(_place, "locked", is_locked=True)
    _refuses(_place, "self_nest", item_id=BAG, container_id=BAG)
    _refuses(_place, "cycle", ancestor_ids=["outer-1", BAG], max_nesting_depth=4)
    _refuses(_place, "bad_chain", ancestor_ids="outer-1")
    _refuses(_place, "bad_chain", ancestor_ids=["outer-1", 2])
    _refuses(_place, "bad_depth", max_nesting_depth=0)
    _refuses(_place, "bad_depth", max_nesting_depth=True)
    _refuses(_place, "too_deep", ancestor_ids=["outer-1"], max_nesting_depth=1)
    _refuses(_place, "over_capacity", held_count=2, capacity=2)
    _refuses(_place, "over_capacity", held_count=0, capacity=0)
    _refuses(
        _place,
        "type_refused",
        allowed_types=["material"],
        item_definition_type="document",
    )


def test_remove_keeps_the_content_owner() -> None:
    removed = _remove()
    assert removed == {
        "kind": "container_remove",
        "event": "item.removed_from_container",
        "item_id": ITEM,
        "container_id": BAG,
        "content_owner_id": CONTENT_OWNER,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_remove_refusals() -> None:
    _refuses(_remove, "id_missing", item_id="")
    _refuses(_remove, "id_missing", container_id=None)
    _refuses(_remove, "id_missing", content_owner_id="")
    _refuses(_remove, "ownership_changed", owner_changed=True)


def test_moved_leaves_content_records() -> None:
    moved = _moved()
    assert moved == {
        "kind": "container_moved",
        "container_id": BAG,
        "contents_records_unchanged": True,
        "location_type": "container",
        "location_ref": BAG,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_moved_refusals() -> None:
    _refuses(_moved, "id_missing", container_id="")
    _refuses(_moved, "contents_rewritten", rewrite_contents=True)


def test_destroyed_keeps_contents() -> None:
    lost = _destroyed()
    assert lost == {
        "kind": "container_destroyed",
        "container_id": BAG,
        "contents_exist": True,
        "contents_location": "lost",
        "holds_sol": False,
        "writes_balance": False,
    }
    unknown = _destroyed(next_location="unknown")
    assert unknown["contents_exist"] is True
    assert unknown["contents_location"] == "unknown"
    assert unknown["holds_sol"] is False
    assert unknown["writes_balance"] is False


def test_destroyed_refusals() -> None:
    _refuses(_destroyed, "id_missing", container_id="")
    _refuses(_destroyed, "contents_destroyed", destroy_contents=True)
    _refuses(_destroyed, "bad_location", next_location="inventory")
    _refuses(_destroyed, "bad_location", next_location="")
