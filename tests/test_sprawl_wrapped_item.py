from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_wrapped_item as wrapped


OWNER = "owner-1"
BRIDGE = "bridge-1"


def _call(**overrides: object) -> dict[str, object]:
    payload = {
        "wrap_id": "wrap-1",
        "item_id": "item-1",
        "owner_subject_id": OWNER,
        "bridge_subject_id": BRIDGE,
        "lifecycle": "wrapped_external",
        "action": "wear",
        "external_active": True,
        "native_active": False,
        "owner_changed": False,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    payload.update(overrides)
    return wrapped.check_wrapped_action(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _call(**overrides)
    except wrapped.WrappedItemError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_ordinary_transfer_is_refused_while_wrapped() -> None:
    _refuses("ordinary_transfer_blocked", action="ordinary_transfer")


def test_second_wrap_is_refused() -> None:
    _refuses("two_wraps", action="second_wrap")
    _refuses(
        "not_wrapped",
        lifecycle="active",
        action="second_wrap",
        external_active=False,
        native_active=True,
    )


def test_wear_and_place_while_wrapped() -> None:
    for action in ("wear", "place"):
        seen = _call(action=action)
        assert seen["kind"] == "wrapped_action"
        assert seen["action"] == action
        assert seen["lifecycle"] == "wrapped_external"
        assert seen["owner_subject_id"] == OWNER
        assert seen["bridge_subject_id"] == BRIDGE
        assert seen["ordinary_transfer_blocked"] is True
        assert seen["external_active"] is True
        assert seen["native_active"] is False
        assert seen["holds_sol"] is False
        assert seen["writes_balance"] is False
        assert seen["item_deleted"] is False


def test_active_item_transfer() -> None:
    seen = _call(
        lifecycle="active",
        action="ordinary_transfer",
        external_active=False,
        native_active=True,
    )
    assert seen == {
        "kind": "wrapped_action",
        "wrap_id": "wrap-1",
        "item_id": "item-1",
        "owner_subject_id": OWNER,
        "bridge_subject_id": BRIDGE,
        "action": "ordinary_transfer",
        "lifecycle": "active",
        "ordinary_transfer_blocked": False,
        "external_active": False,
        "native_active": True,
        "holds_sol": False,
        "writes_balance": False,
        "item_deleted": False,
    }
    for action in ("wear", "place"):
        allowed = _call(
            lifecycle="active",
            action=action,
            external_active=False,
            native_active=True,
        )
        assert allowed["action"] == action
        assert allowed["owner_subject_id"] == OWNER
        assert allowed["ordinary_transfer_blocked"] is False
        assert allowed["item_deleted"] is False
        assert allowed["holds_sol"] is False
        assert allowed["writes_balance"] is False


def test_two_active_representations_are_refused() -> None:
    _refuses("two_active", external_active=True, native_active=True)
    _refuses(
        "two_active",
        lifecycle="active",
        action="ordinary_transfer",
        external_active=True,
        native_active=True,
    )


def test_deleted_item_is_refused() -> None:
    _refuses("item_deleted", item_deleted=True)
    _refuses(
        "item_deleted",
        lifecycle="active",
        action="ordinary_transfer",
        external_active=False,
        native_active=True,
        item_deleted=True,
    )
    _refuses("item_deleted", item_deleted=1)


def test_balance_owner_and_identity_are_refused() -> None:
    _refuses("holds_sol", holds_sol=True)
    _refuses("holds_sol", holds_sol=1)
    _refuses("server_balance", writes_balance=True)
    _refuses("server_balance", writes_balance=1)
    _refuses("owner_unchanged", owner_changed=True)
    _refuses("owner_unchanged", owner_changed=1)
    _refuses("id_missing", wrap_id="")
    _refuses("id_missing", item_id="")
    _refuses("id_missing", owner_subject_id="")
    _refuses("id_missing", bridge_subject_id="")
    _refuses("id_missing", wrap_id=None)
    _refuses("same_party", bridge_subject_id=OWNER)
    _refuses("bad_lifecycle", lifecycle="retired")
    _refuses("bad_lifecycle", lifecycle=None)
    _refuses("bad_action", action="drop")
    _refuses("bad_action", action=None)
    _refuses("external_mismatch", external_active=False)
    _refuses(
        "native_mismatch",
        lifecycle="active",
        action="wear",
        external_active=False,
        native_active=False,
    )
