from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_ownership as ownership


SELLER = "seller-1"
BUYER = "buyer-1"
OTHER = "actor-9"


def _observe(**overrides: object) -> dict[str, object]:
    payload = {
        "ownership_id": "own-1",
        "asset_ref": "item:item-1",
        "owner_subject_id": SELLER,
        "owner_subject_type": "canonical_identity",
        "prior_owner_subject_id": "",
        "buyer_subject_id": "",
        "acquired_via_event_id": "event-1",
        "acquired_at": 1_700_000_000,
        "record_state": "active",
        "prior_visible": False,
        "signature_seen": False,
        "direct_gift": False,
        "two_active": False,
        "holds_sol": False,
        "writes_balance": False,
        "timer_expired": False,
    }
    payload.update(overrides)
    return ownership.check_ownership_transfer(**payload)


def _refuses(code: str, **overrides: object) -> None:
    try:
        _observe(**overrides)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_open_keeps_the_owner() -> None:
    opened = _observe()
    assert opened == {
        "kind": "ownership_transfer",
        "event": "ownership_opened",
        "ownership_id": "own-1",
        "asset_ref": "item:item-1",
        "owner_subject_id": SELLER,
        "owner_subject_type": "canonical_identity",
        "prior_owner_subject_id": "",
        "buyer_subject_id": "",
        "acquired_via_event_id": "event-1",
        "acquired_at": 1_700_000_000,
        "record_state": "active",
        "prior_visible": False,
        "signature_seen": False,
        "direct_gift": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert opened["owner_subject_id"] == SELLER


def test_open_accepts_each_subject_type() -> None:
    local = _observe(owner_subject_type="local_actor")
    service = _observe(owner_subject_type="service_principal")
    assert local["owner_subject_type"] == "local_actor"
    assert local["event"] == "ownership_opened"
    assert service["owner_subject_type"] == "service_principal"
    assert service["holds_sol"] is False
    assert service["writes_balance"] is False


def test_pending_is_not_the_buyer_and_not_a_credit() -> None:
    pending = _observe(
        record_state="pending_transfer",
        buyer_subject_id=BUYER,
    )
    assert pending["kind"] == "ownership_transfer"
    assert pending["event"] == "ownership_pending"
    assert pending["record_state"] == "pending_transfer"
    assert pending["owner_subject_id"] == SELLER
    assert pending["owner_subject_id"] != pending["buyer_subject_id"]
    assert pending["buyer_subject_id"] == BUYER
    assert pending["signature_seen"] is False
    assert pending["holds_sol"] is False
    assert pending["writes_balance"] is False
    assert pending["direct_gift"] is False
    stayed = _observe(
        record_state="pending_transfer",
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        prior_visible=True,
    )
    assert stayed["event"] == "ownership_pending"
    assert stayed["owner_subject_id"] == SELLER
    assert stayed["owner_subject_id"] != BUYER
    assert stayed["holds_sol"] is False
    assert stayed["writes_balance"] is False


def test_pending_is_buyer() -> None:
    _refuses(
        "pending_is_buyer",
        record_state="pending_transfer",
        owner_subject_id=BUYER,
        buyer_subject_id=BUYER,
        prior_owner_subject_id=SELLER,
    )
    _refuses(
        "pending_is_buyer",
        record_state="pending_transfer",
        owner_subject_id=BUYER,
        buyer_subject_id=BUYER,
    )


def test_pending_moved_owner() -> None:
    _refuses(
        "pending_moved_owner",
        record_state="pending_transfer",
        owner_subject_id=OTHER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
    )


def test_pending_signature_does_not_move_the_item() -> None:
    _refuses(
        "pending_signature",
        record_state="pending_transfer",
        buyer_subject_id=BUYER,
        signature_seen=True,
    )
    _refuses(
        "bad_state",
        record_state="pending_transfer",
        buyer_subject_id=BUYER,
        direct_gift=True,
    )
    _refuses(
        "id_missing",
        record_state="pending_transfer",
        buyer_subject_id="",
    )


def test_listed_sale_moves_to_the_buyer() -> None:
    sold = _observe(
        owner_subject_id=BUYER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=True,
        direct_gift=False,
        prior_visible=True,
        acquired_via_event_id="event-sale",
        acquired_at=1_700_000_100,
    )
    assert sold == {
        "kind": "ownership_transfer",
        "event": "ownership_transferred",
        "ownership_id": "own-1",
        "asset_ref": "item:item-1",
        "owner_subject_id": BUYER,
        "owner_subject_type": "canonical_identity",
        "prior_owner_subject_id": SELLER,
        "buyer_subject_id": BUYER,
        "acquired_via_event_id": "event-sale",
        "acquired_at": 1_700_000_100,
        "record_state": "active",
        "prior_visible": True,
        "signature_seen": True,
        "direct_gift": False,
        "holds_sol": False,
        "writes_balance": False,
    }


def test_hidden_history_is_refused() -> None:
    _refuses(
        "history_hidden",
        owner_subject_id=BUYER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=True,
        prior_visible=False,
    )
    _refuses(
        "history_hidden",
        owner_subject_id=BUYER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        direct_gift=True,
        signature_seen=False,
        prior_visible=False,
    )


def test_missing_signature_is_not_a_moved_owner() -> None:
    _refuses(
        "signature_absent",
        owner_subject_id=BUYER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=False,
        direct_gift=False,
        prior_visible=True,
    )
    _refuses(
        "signature_absent",
        owner_subject_id=SELLER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=False,
        direct_gift=False,
        prior_visible=True,
    )


def test_gift_moves_without_a_signature() -> None:
    gifted = _observe(
        owner_subject_id=BUYER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=False,
        direct_gift=True,
        prior_visible=True,
    )
    assert gifted["event"] == "ownership_transferred"
    assert gifted["owner_subject_id"] == BUYER
    assert gifted["direct_gift"] is True
    assert gifted["signature_seen"] is False
    assert gifted["prior_visible"] is True
    assert gifted["holds_sol"] is False
    assert gifted["writes_balance"] is False
    _refuses(
        "gift_has_signature",
        owner_subject_id=BUYER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=True,
        direct_gift=True,
        prior_visible=True,
    )


def test_new_owner_must_be_the_buyer() -> None:
    _refuses(
        "owner_not_buyer",
        owner_subject_id=SELLER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=True,
        direct_gift=False,
        prior_visible=True,
    )
    _refuses(
        "owner_not_buyer",
        owner_subject_id=OTHER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=False,
        direct_gift=True,
        prior_visible=True,
    )


def test_suspended_keeps_the_owner() -> None:
    suspended = _observe(
        record_state="suspended",
        prior_owner_subject_id=SELLER,
        buyer_subject_id="",
        prior_visible=True,
    )
    assert suspended["event"] == "ownership_suspended"
    assert suspended["owner_subject_id"] == SELLER
    assert suspended["prior_owner_subject_id"] == SELLER
    assert suspended["buyer_subject_id"] == ""
    assert suspended["record_state"] == "suspended"
    assert suspended["holds_sol"] is False
    assert suspended["writes_balance"] is False
    _refuses(
        "suspended_moved_owner",
        record_state="suspended",
        owner_subject_id=OTHER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id="",
    )
    _refuses(
        "suspended_has_buyer",
        record_state="suspended",
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
    )
    _refuses(
        "suspended_moved_owner",
        record_state="suspended",
        prior_owner_subject_id="",
        buyer_subject_id="",
    )


def test_timer_does_not_expire_ownership() -> None:
    _refuses("ownership_does_not_expire", timer_expired=True)
    _refuses(
        "ownership_does_not_expire",
        timer_expired=True,
        record_state="pending_transfer",
        buyer_subject_id=BUYER,
    )


def test_holds_sol_and_server_balance() -> None:
    _refuses("holds_sol", holds_sol=True)
    _refuses("server_balance", writes_balance=True)
    _refuses("holds_sol", holds_sol=True, writes_balance=True)


def test_two_active_owners() -> None:
    _refuses("two_active_owners", two_active=True)
    _refuses(
        "two_active_owners",
        two_active=True,
        owner_subject_id=BUYER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=True,
        prior_visible=True,
    )


def test_revocation_is_not_a_transfer() -> None:
    _refuses("revocation_not_transfer", record_state="revoked")
    _refuses(
        "revocation_not_transfer",
        record_state="revoked",
        owner_subject_id=BUYER,
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=True,
        prior_visible=True,
    )


def test_bad_state_and_subject_type() -> None:
    _refuses("bad_state", record_state="sold")
    _refuses("bad_state", record_state="")
    _refuses("bad_state", record_state="REVOKED")
    _refuses("bad_subject_type", owner_subject_type="wallet")
    _refuses("bad_subject_type", owner_subject_type="")
    _refuses("bad_state", signature_seen=True)
    _refuses("bad_state", direct_gift=True)
    _refuses("bad_state", prior_visible=True)
    _refuses("id_missing", prior_owner_subject_id=SELLER)
    _refuses("id_missing", buyer_subject_id=BUYER)


def test_empty_ids() -> None:
    _refuses("id_missing", ownership_id="")
    _refuses("id_missing", asset_ref="")
    _refuses("id_missing", owner_subject_id="")
    _refuses("id_missing", acquired_via_event_id="")
    _refuses("id_missing", ownership_id=None)
    _refuses("id_missing", buyer_subject_id=None)


def test_acquired_at_must_be_int() -> None:
    _refuses("bad_time", acquired_at="1700000000")
    _refuses("bad_time", acquired_at=True)
    _refuses("bad_time", acquired_at=None)


def test_keyword_only() -> None:
    try:
        ownership.check_ownership_transfer(
            "own-1",
            "item:item-1",
            SELLER,
            "canonical_identity",
            "",
            "",
            "event-1",
            1,
            "active",
            False,
            False,
            False,
            False,
            False,
            False,
            False,
        )
    except TypeError:
        return
    raise AssertionError("positional")


def test_non_bool_flags_refuse() -> None:
    _refuses("ownership_does_not_expire", timer_expired=1)
    _refuses("holds_sol", holds_sol="yes")
    _refuses("server_balance", writes_balance=1)
    _refuses("two_active_owners", two_active=1)
    _refuses("bad_state", signature_seen="no")
    _refuses("bad_state", direct_gift=0)
    _refuses("bad_state", prior_visible=0)


def test_module_writes_nothing() -> None:
    source = (NODE / "src" / "sprawl_ownership.py").read_text(encoding="utf-8")
    assert "sqlite" not in source
    assert "INSERT" not in source
    assert "open(" not in source
    assert "sprawl_" not in source
