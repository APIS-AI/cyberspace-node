from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_instance as item


OWNER = "owner-1"
OTHER = "actor-2"

_PAIRS = (
    ("active", "suspended", False, "item.status_changed"),
    ("active", "quarantined", False, "item.status_changed"),
    ("active", "wrapped_external", True, "item.status_changed"),
    ("active", "destroyed", False, "item.destroyed"),
    ("suspended", "active", False, "item.status_changed"),
    ("suspended", "quarantined", False, "item.status_changed"),
    ("suspended", "destroyed", False, "item.destroyed"),
    ("quarantined", "active", False, "item.status_changed"),
    ("quarantined", "suspended", False, "item.status_changed"),
    ("quarantined", "destroyed", False, "item.destroyed"),
    ("wrapped_external", "active", False, "item.status_changed"),
    ("wrapped_external", "destroyed", False, "item.destroyed"),
)


def _create(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": "item-1",
        "definition_id": "def-1",
        "owner_subject_id": OWNER,
        "possessor_subject_id": OWNER,
        "created_by_event_id": "evt-1",
        "is_fungible": False,
        "quantity": 1,
        "definition_exists": True,
        "definition_may_mint": True,
        "definition_type": "material",
        "location_type": "avatar_inventory",
        "location_ref": OWNER,
    }
    payload.update(overrides)
    return item.check_item_create(**payload)


def _life(**overrides: object) -> dict[str, object]:
    payload = {
        "item_id": "item-1",
        "from_state": "active",
        "to_state": "suspended",
        "authorized": True,
        "is_fungible_changed": False,
        "ordinary_transfer": False,
    }
    payload.update(overrides)
    return item.check_item_lifecycle(**payload)


def _refuses_create(code: str, **overrides: object) -> None:
    try:
        _create(**overrides)
    except item.ItemInstanceError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _refuses_life(code: str, **overrides: object) -> None:
    try:
        _life(**overrides)
    except item.ItemInstanceError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_create_starts_active_and_keeps_both_parties() -> None:
    made = _create()
    assert made == {
        "kind": "item_created",
        "event": "item.created",
        "item_id": "item-1",
        "definition_id": "def-1",
        "owner_subject_id": OWNER,
        "possessor_subject_id": OWNER,
        "created_by_event_id": "evt-1",
        "is_fungible": False,
        "quantity": 1,
        "definition_type": "material",
        "location_type": "avatar_inventory",
        "location_ref": OWNER,
        "lifecycle": "active",
        "one_owner": True,
        "one_possession": True,
        "destroyed_at": None,
        "record_kept": True,
        "holds_sol": False,
        "writes_balance": False,
        "credit_is_balance": False,
    }
    assert "signature" not in made
    assert "balance" not in made
    handed = _create(
        possessor_subject_id=OTHER,
        location_type="booth",
        location_ref="booth-3",
    )
    assert handed["owner_subject_id"] == OWNER
    assert handed["possessor_subject_id"] == OTHER
    assert handed["one_owner"] is True
    assert handed["one_possession"] is True
    assert handed["lifecycle"] == "active"
    assert handed["destroyed_at"] is None
    assert handed["event"] == "item.created"
    assert handed["holds_sol"] is False
    assert handed["writes_balance"] is False


def test_fungible_stack_and_service_token_are_not_a_balance() -> None:
    stack = _create(is_fungible=True, quantity=8)
    assert stack["is_fungible"] is True
    assert stack["quantity"] == 8
    assert stack["lifecycle"] == "active"
    assert stack["credit_is_balance"] is False
    assert stack["writes_balance"] is False
    assert stack["holds_sol"] is False
    one = _create(is_fungible=True, quantity=1, definition_type="service_token")
    assert one["definition_type"] == "service_token"
    assert one["credit_is_balance"] is False
    assert one["writes_balance"] is False
    assert one["record_kept"] is True
    for kind in (
        "container",
        "consumable",
        "document",
        "attachment_only",
        "unknown-relic",
    ):
        seen = _create(definition_type=kind, is_fungible=True, quantity=2)
        assert seen["definition_type"] == kind
        assert seen["credit_is_balance"] is False
        assert seen["event"] == "item.created"
        assert seen["holds_sol"] is False
        assert seen["writes_balance"] is False


def test_each_create_refusal() -> None:
    for key in (
        "item_id",
        "definition_id",
        "owner_subject_id",
        "possessor_subject_id",
        "created_by_event_id",
    ):
        _refuses_create("id_missing", **{key: ""})
        _refuses_create("id_missing", **{key: None})
    _refuses_create("definition_missing", definition_exists=False)
    _refuses_create("definition_missing", definition_exists=None)
    _refuses_create("definition_missing", definition_exists=False, definition_may_mint=False)
    _refuses_create("mint_closed", definition_may_mint=False)
    _refuses_create("mint_closed", definition_may_mint=None)
    _refuses_create("bad_fungible", is_fungible=None)
    _refuses_create("bad_fungible", is_fungible=1)
    _refuses_create("bad_fungible", is_fungible="yes")
    _refuses_create("quantity_fixed", is_fungible=False, quantity=0)
    _refuses_create("quantity_fixed", is_fungible=False, quantity=2)
    _refuses_create("quantity_fixed", is_fungible=False, quantity=True)
    _refuses_create("quantity_fixed", is_fungible=False, quantity=1.0)
    _refuses_create("quantity_low", is_fungible=True, quantity=0)
    _refuses_create("quantity_low", is_fungible=True, quantity=-3)
    _refuses_create("quantity_low", is_fungible=True, quantity=True)
    _refuses_create("quantity_low", is_fungible=True, quantity=1.5)
    _refuses_create("bad_location", location_type="")
    _refuses_create("bad_location", location_type=None)
    _refuses_create("bad_location", location_ref="")
    _refuses_create("bad_location", location_ref=None)
    _refuses_create("bad_location", location_type="room", location_ref="")


def test_each_allowed_lifecycle_pair() -> None:
    for source, target, blocked, event in _PAIRS:
        seen = _life(from_state=source, to_state=target, ordinary_transfer=False)
        assert seen["from_state"] == source
        assert seen["to_state"] == target
        assert seen["event"] == event
        assert seen["ordinary_transfer_blocked"] is blocked
        assert seen["record_kept"] is True
        assert seen["deleted"] is False
        assert seen["holds_sol"] is False
        assert seen["writes_balance"] is False
        assert seen["item_id"] == "item-1"
        assert "signature" not in seen
        assert "balance" not in seen
    gone = _life(from_state="quarantined", to_state="destroyed")
    assert gone == {
        "kind": "item_lifecycle",
        "event": "item.destroyed",
        "item_id": "item-1",
        "from_state": "quarantined",
        "to_state": "destroyed",
        "ordinary_transfer_blocked": False,
        "record_kept": True,
        "deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    wrapped = _life(
        from_state="active",
        to_state="wrapped_external",
        ordinary_transfer=True,
    )
    assert wrapped["ordinary_transfer_blocked"] is True
    assert wrapped["event"] == "item.status_changed"
    assert wrapped["from_state"] == "active"
    assert wrapped["to_state"] == "wrapped_external"
    moved = _life(from_state="active", to_state="suspended", ordinary_transfer=True)
    assert moved["ordinary_transfer_blocked"] is False
    assert moved["event"] == "item.status_changed"


def test_each_lifecycle_refusal() -> None:
    _refuses_life("id_missing", item_id="")
    _refuses_life("id_missing", item_id=None)
    for bad in ("", "gone", None, "Active", "wrapped"):
        _refuses_life("bad_state", from_state=bad)
        _refuses_life("bad_state", to_state=bad)
    for source, target in (
        ("active", "active"),
        ("suspended", "wrapped_external"),
        ("suspended", "suspended"),
        ("quarantined", "wrapped_external"),
        ("quarantined", "quarantined"),
        ("wrapped_external", "suspended"),
        ("wrapped_external", "quarantined"),
        ("destroyed", "active"),
        ("destroyed", "destroyed"),
        ("destroyed", "suspended"),
    ):
        _refuses_life("bad_transition", from_state=source, to_state=target)
    _refuses_life("unauthorized", authorized=False)
    _refuses_life("unauthorized", authorized=None)
    _refuses_life(
        "unauthorized",
        from_state="wrapped_external",
        to_state="active",
        authorized=False,
        ordinary_transfer=True,
    )
    _refuses_life("fungible_immutable", is_fungible_changed=True)
    _refuses_life("fungible_immutable", is_fungible_changed=None)
    _refuses_life(
        "fungible_immutable",
        from_state="wrapped_external",
        to_state="active",
        is_fungible_changed=True,
        ordinary_transfer=True,
    )
    _refuses_life(
        "bad_transition",
        from_state="wrapped_external",
        to_state="suspended",
        ordinary_transfer=True,
    )
    _refuses_life(
        "transfer_blocked",
        from_state="wrapped_external",
        to_state="active",
        ordinary_transfer=True,
    )
    _refuses_life(
        "transfer_blocked",
        from_state="wrapped_external",
        to_state="destroyed",
        ordinary_transfer=True,
    )
