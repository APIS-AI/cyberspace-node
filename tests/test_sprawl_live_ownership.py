from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_ownership as live
import sprawl_live_trade as trade
import sprawl_ownership as ownership
import sprawl_seen_fee as seen


SELLER = "seller-1"
BUYER = "buyer-1"
OTHER = "actor-9"
WALLET = "T7XmrYDL3CAqjNjesM1SmM8bhPTPvWswFA8HfzFEgwS"
OTHER_WALLET = "3cjJQtPEr555rKspa1VYkFXgqwoE7JPN2mcWWSXAjhQj"
PRICE = 1_500_001
SIG = (
    "5NmDvu4wWd4iFFPK3pWK4arXTr58onHP"
    "AAWHVLNnb17PR5Z7Js3PsKvkTCqdZWiK"
    "3g2wuQqfiiFrMqYziT3wVDwQ"
)
OTHER_SIG = (
    "4sngq5wLgf23EX2GNYed8NWE5jtARbpk"
    "W2zwEcwLEEg9Adum48ozQgzJuFpwFjg1"
    "4j6Qim433fJgDiJ9aiP184TW"
)
COLUMNS = [
    "ownership_id",
    "asset_ref",
    "owner_subject_id",
    "owner_subject_type",
    "prior_owner_subject_id",
    "buyer_subject_id",
    "acquired_via_event_id",
    "acquired_at",
    "record_state",
    "prior_visible",
    "signature_seen",
    "direct_gift",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-ownership-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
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
    }
    payload.update(overrides)
    return live.store_ownership(conn, **payload)


def _row(conn: sqlite3.Connection, ownership_id: str = "own-1") -> tuple:
    found = conn.execute(
        """
        SELECT ownership_id, asset_ref, owner_subject_id, owner_subject_type,
               prior_owner_subject_id, buyer_subject_id, acquired_via_event_id,
               acquired_at, record_state, prior_visible, signature_seen,
               direct_gift
        FROM live_ownership
        WHERE ownership_id = ?
        """,
        (ownership_id,),
    ).fetchone()
    assert found is not None
    return found


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _sale(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "owner_subject_id": BUYER,
        "prior_owner_subject_id": SELLER,
        "buyer_subject_id": BUYER,
        "signature_seen": True,
        "direct_gift": False,
        "prior_visible": True,
        "acquired_via_event_id": "event-sale",
        "acquired_at": 1_700_000_100,
    }
    payload.update(overrides)
    return payload


def test_open_stores_the_owner_and_not_a_balance() -> None:
    conn = _private()
    opened = _store(conn, owner_subject_type="local_actor")
    assert opened["kind"] == "ownership_transfer"
    assert opened["event"] == "ownership_opened"
    assert opened["ownership_id"] == "own-1"
    assert opened["asset_ref"] == "item:item-1"
    assert opened["owner_subject_id"] == SELLER
    assert opened["owner_subject_type"] == "local_actor"
    assert opened["prior_owner_subject_id"] == ""
    assert opened["buyer_subject_id"] == ""
    assert opened["acquired_via_event_id"] == "event-1"
    assert opened["acquired_at"] == 1_700_000_000
    assert opened["record_state"] == "active"
    assert opened["prior_visible"] is False
    assert opened["signature_seen"] is False
    assert opened["direct_gift"] is False
    assert opened["holds_sol"] is False
    assert opened["writes_balance"] is False
    assert _row(conn) == (
        "own-1",
        "item:item-1",
        SELLER,
        "local_actor",
        "",
        "",
        "event-1",
        1_700_000_000,
        "active",
        0,
        0,
        0,
    )
    assert _tables(conn) == ["live_ownership"]
    columns = [info[1] for info in conn.execute("PRAGMA table_info(live_ownership)")]
    assert columns == COLUMNS
    for name in columns:
        for banned in ("lamport", "balance", "fee", "sol"):
            assert banned not in name


def test_a_refused_open_writes_nothing() -> None:
    conn = _private()
    try:
        _store(conn, holds_sol=True)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("two_active_owners", {"two_active": True}),
        ("ownership_does_not_expire", {"timer_expired": True}),
        ("revocation_not_transfer", {"record_state": "revoked"}),
        ("bad_state", {"record_state": "closed"}),
        ("bad_subject_type", {"owner_subject_type": "plugin"}),
        ("id_missing", {"ownership_id": ""}),
    )
    for code, overrides in refused:
        try:
            _store(conn, **overrides)
        except ownership.OwnershipTransferError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_ownership").fetchone()[0] == 0


def test_a_second_open_is_a_status_mismatch() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(conn)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _store(conn, holds_sol=True)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _store(conn, record_state="revoked")
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _store(conn, prior_owner_subject_id=SELLER)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == SELLER
    assert _row(conn)[8] == "active"


def test_pending_keeps_the_seller() -> None:
    conn = _private()
    _store(conn)
    pending = _store(
        conn,
        record_state="pending_transfer",
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        prior_visible=True,
        acquired_via_event_id="event-pending",
        acquired_at=1_700_000_050,
    )
    assert pending["event"] == "ownership_pending"
    assert pending["owner_subject_id"] == SELLER
    assert pending["buyer_subject_id"] == BUYER
    assert pending["signature_seen"] is False
    assert pending["direct_gift"] is False
    assert pending["holds_sol"] is False
    assert pending["writes_balance"] is False
    assert _row(conn) == (
        "own-1",
        "item:item-1",
        SELLER,
        "canonical_identity",
        SELLER,
        BUYER,
        "event-pending",
        1_700_000_050,
        "pending_transfer",
        1,
        0,
        0,
    )


def test_a_second_pending_is_a_status_mismatch() -> None:
    conn = _private()
    _store(conn)
    _store(
        conn,
        record_state="pending_transfer",
        buyer_subject_id=BUYER,
    )
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(
            conn,
            record_state="pending_transfer",
            buyer_subject_id=BUYER,
            holds_sol=True,
        )
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _store(conn, record_state="suspended", prior_owner_subject_id=SELLER)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == SELLER
    assert _row(conn)[5] == BUYER
    assert _row(conn)[8] == "pending_transfer"


def _list(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "listing_id": "list-1",
        "seller_subject_id": SELLER,
        "asset_refs": ["item:item-1"],
        "payment": "sol",
        "listed_price": PRICE,
        "listing_wallet": WALLET,
        "status": "listing_open",
        "created_at": 1_000,
        "expires_at": 2_000,
    }
    payload.update(overrides)
    return trade.open_listing(conn, **payload)


def _seen(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "signature": SIG,
        "recipient_wallet": WALLET,
        "principal": PRICE,
    }
    payload.update(overrides)
    return seen.remember(conn, **payload)


def test_a_listed_sale_without_a_stored_signature_leaves_the_seller() -> None:
    conn = _private()
    _store(conn)
    _store(conn, record_state="pending_transfer", buyer_subject_id=BUYER)
    _list(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(conn, **_sale())
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "signature_not_seen"
    else:
        raise AssertionError("signature_not_seen")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == SELLER
    assert _row(conn)[8] == "pending_transfer"


def test_a_listed_sale_from_pending_moves_the_owner_to_the_buyer() -> None:
    conn = _private()
    _store(conn)
    _store(conn, record_state="pending_transfer", buyer_subject_id=BUYER)
    _list(conn)
    _seen(conn)
    sold = _store(
        conn,
        **_sale(owner_subject_type="service_principal"),
        fee_signature=SIG,
    )
    assert sold["event"] == "ownership_transferred"
    assert sold["owner_subject_id"] == BUYER
    assert sold["prior_owner_subject_id"] == SELLER
    assert sold["buyer_subject_id"] == BUYER
    assert sold["signature_seen"] is True
    assert sold["direct_gift"] is False
    assert sold["prior_visible"] is True
    assert sold["holds_sol"] is False
    assert sold["writes_balance"] is False
    assert _row(conn) == (
        "own-1",
        "item:item-1",
        BUYER,
        "service_principal",
        SELLER,
        BUYER,
        "event-sale",
        1_700_000_100,
        "active",
        1,
        1,
        0,
    )
    columns = [info[1] for info in conn.execute("PRAGMA table_info(live_ownership)")]
    assert SIG not in columns
    assert "signature" not in columns
    seen_columns = [
        info[1] for info in conn.execute("PRAGMA table_info(seen_fee_signature)")
    ]
    for name in seen_columns:
        for banned in ("lamport", "balance", "fee"):
            assert banned not in name


def test_a_gift_from_open_moves_without_a_signature() -> None:
    conn = _private()
    _store(conn)
    gifted = _store(
        conn,
        owner_subject_id=BUYER,
        owner_subject_type="local_actor",
        prior_owner_subject_id=SELLER,
        buyer_subject_id=BUYER,
        signature_seen=False,
        direct_gift=True,
        prior_visible=True,
        acquired_via_event_id="event-gift",
        acquired_at=1_700_000_080,
    )
    assert gifted["event"] == "ownership_transferred"
    assert gifted["owner_subject_id"] == BUYER
    assert gifted["direct_gift"] is True
    assert gifted["signature_seen"] is False
    assert gifted["holds_sol"] is False
    assert _row(conn) == (
        "own-1",
        "item:item-1",
        BUYER,
        "local_actor",
        SELLER,
        BUYER,
        "event-gift",
        1_700_000_080,
        "active",
        1,
        0,
        1,
    )


def test_suspend_keeps_the_owner() -> None:
    conn = _private()
    _store(conn)
    suspended = _store(
        conn,
        record_state="suspended",
        prior_owner_subject_id=SELLER,
        buyer_subject_id="",
        prior_visible=True,
        acquired_via_event_id="event-suspend",
        acquired_at=1_700_000_040,
    )
    assert suspended["event"] == "ownership_suspended"
    assert suspended["owner_subject_id"] == SELLER
    assert suspended["buyer_subject_id"] == ""
    assert suspended["holds_sol"] is False
    assert suspended["writes_balance"] is False
    assert _row(conn) == (
        "own-1",
        "item:item-1",
        SELLER,
        "canonical_identity",
        SELLER,
        "",
        "event-suspend",
        1_700_000_040,
        "suspended",
        1,
        0,
        0,
    )


def test_a_refused_step_leaves_the_open_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        (
            "holds_sol",
            {
                "record_state": "pending_transfer",
                "buyer_subject_id": BUYER,
                "holds_sol": True,
            },
        ),
        (
            "server_balance",
            {
                "record_state": "pending_transfer",
                "buyer_subject_id": BUYER,
                "writes_balance": True,
            },
        ),
        (
            "ownership_does_not_expire",
            {
                "record_state": "pending_transfer",
                "buyer_subject_id": BUYER,
                "timer_expired": True,
            },
        ),
        (
            "pending_signature",
            {
                "record_state": "pending_transfer",
                "buyer_subject_id": BUYER,
                "signature_seen": True,
            },
        ),
        (
            "bad_state",
            {
                "record_state": "pending_transfer",
                "buyer_subject_id": BUYER,
                "direct_gift": True,
            },
        ),
        (
            "id_missing",
            {"record_state": "pending_transfer", "buyer_subject_id": ""},
        ),
        (
            "pending_is_buyer",
            {
                "record_state": "pending_transfer",
                "owner_subject_id": SELLER,
                "buyer_subject_id": SELLER,
            },
        ),
        (
            "suspended_has_buyer",
            {
                "record_state": "suspended",
                "prior_owner_subject_id": SELLER,
                "buyer_subject_id": BUYER,
            },
        ),
        (
            "signature_absent",
            {
                "owner_subject_id": BUYER,
                "prior_owner_subject_id": SELLER,
                "buyer_subject_id": BUYER,
                "signature_seen": False,
                "direct_gift": False,
                "prior_visible": True,
            },
        ),
        (
            "gift_has_signature",
            {
                "owner_subject_id": BUYER,
                "prior_owner_subject_id": SELLER,
                "buyer_subject_id": BUYER,
                "signature_seen": True,
                "direct_gift": True,
                "prior_visible": True,
            },
        ),
        (
            "history_hidden",
            {
                "owner_subject_id": BUYER,
                "prior_owner_subject_id": SELLER,
                "buyer_subject_id": BUYER,
                "signature_seen": True,
                "prior_visible": False,
            },
        ),
        (
            "owner_not_buyer",
            {
                "owner_subject_id": SELLER,
                "prior_owner_subject_id": SELLER,
                "buyer_subject_id": BUYER,
                "signature_seen": True,
                "prior_visible": True,
            },
        ),
    )
    for code, overrides in refused:
        try:
            _store(conn, **overrides)
        except ownership.OwnershipTransferError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert _row(conn)[2] == SELLER
    assert _row(conn)[5] == ""
    assert _row(conn)[8] == "active"


def test_a_missing_ownership_writes_nothing() -> None:
    conn = _private()
    try:
        _store(conn, **_sale())
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "ownership_missing"
    else:
        raise AssertionError("ownership_missing")
    assert _tables(conn) == []

    pending = _private()
    try:
        _store(pending, record_state="pending_transfer", buyer_subject_id=BUYER)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "ownership_missing"
    else:
        raise AssertionError("ownership_missing")
    assert _tables(pending) == []

    refused = _private()
    try:
        _store(refused, **_sale(holds_sol=True))
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert _tables(refused) == []


def test_a_different_asset_or_owner_is_an_ownership_mismatch() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    mismatched = (
        {
            "record_state": "pending_transfer",
            "buyer_subject_id": BUYER,
            "asset_ref": "item:other",
            "holds_sol": True,
        },
        {
            "record_state": "pending_transfer",
            "buyer_subject_id": BUYER,
            "owner_subject_id": OTHER,
        },
        {
            "record_state": "pending_transfer",
            "buyer_subject_id": BUYER,
            "owner_subject_type": "local_actor",
        },
        {
            "record_state": "suspended",
            "prior_owner_subject_id": SELLER,
            "owner_subject_id": OTHER,
        },
        {
            "owner_subject_id": BUYER,
            "prior_owner_subject_id": OTHER,
            "buyer_subject_id": BUYER,
            "signature_seen": True,
            "prior_visible": True,
            "holds_sol": True,
        },
    )
    for overrides in mismatched:
        try:
            _store(conn, **overrides)
        except ownership.OwnershipTransferError as exc:
            assert exc.code == "ownership_mismatch"
        else:
            raise AssertionError("ownership_mismatch")
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert _row(conn)[1] == "item:item-1"
    assert _row(conn)[2] == SELLER
    assert _row(conn)[3] == "canonical_identity"
    assert _row(conn)[8] == "active"


def test_a_stored_signature_with_the_wrong_principal_does_not_move_the_owner() -> None:
    conn = _private()
    _store(conn)
    _store(conn, record_state="pending_transfer", buyer_subject_id=BUYER)
    _list(conn)
    _seen(conn, principal=PRICE + 1)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(conn, **_sale(), fee_signature=SIG)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "principal_mismatch"
    else:
        raise AssertionError("principal_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == SELLER


def test_a_stored_signature_for_another_wallet_does_not_move_the_owner() -> None:
    conn = _private()
    _store(conn)
    _store(conn, record_state="pending_transfer", buyer_subject_id=BUYER)
    _list(conn)
    _seen(conn, signature=OTHER_SIG, recipient_wallet=OTHER_WALLET)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(conn, **_sale(), fee_signature=OTHER_SIG)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "recipient_mismatch"
    else:
        raise AssertionError("recipient_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == SELLER


def test_two_open_sol_listings_do_not_choose_a_price() -> None:
    conn = _private()
    _store(conn)
    _store(conn, record_state="pending_transfer", buyer_subject_id=BUYER)
    _list(conn)
    _list(conn, listing_id="list-2")
    _seen(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(conn, **_sale(), fee_signature=SIG)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "listing_ambiguous"
    else:
        raise AssertionError("listing_ambiguous")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == SELLER


def test_a_listing_for_another_asset_is_not_this_sale() -> None:
    conn = _private()
    _store(conn)
    _store(conn, record_state="pending_transfer", buyer_subject_id=BUYER)
    _list(conn, asset_refs=["item:item-10"])
    _seen(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(conn, **_sale(), fee_signature=SIG)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "listing_missing"
    else:
        raise AssertionError("listing_missing")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == SELLER


def test_a_moved_row_does_not_move_again() -> None:
    conn = _private()
    _store(conn)
    _list(conn)
    _seen(conn)
    _store(conn, **_sale(), fee_signature=SIG)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(
            conn,
            owner_subject_id=OTHER,
            prior_owner_subject_id=BUYER,
            buyer_subject_id=OTHER,
            direct_gift=True,
            prior_visible=True,
            holds_sol=True,
        )
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _store(conn)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == BUYER
    assert _row(conn)[4] == SELLER
    assert _row(conn)[8] == "active"
    assert _row(conn)[10] == 1


def test_a_suspended_row_does_not_move() -> None:
    conn = _private()
    _store(conn)
    _store(
        conn,
        record_state="suspended",
        prior_owner_subject_id=SELLER,
        prior_visible=True,
    )
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(conn, **_sale())
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _store(conn, record_state="pending_transfer", buyer_subject_id=BUYER)
    except ownership.OwnershipTransferError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[2] == SELLER
    assert _row(conn)[5] == ""
    assert _row(conn)[8] == "suspended"


def test_two_ownerships_stay_separate() -> None:
    conn = _private()
    _store(conn)
    second = _store(
        conn,
        ownership_id="own-2",
        asset_ref="item:item-2",
        owner_subject_id=OTHER,
        owner_subject_type="service_principal",
        acquired_via_event_id="event-2",
        acquired_at=50,
    )
    assert second["ownership_id"] == "own-2"
    assert second["owner_subject_id"] == OTHER
    assert second["event"] == "ownership_opened"
    _store(conn, record_state="pending_transfer", buyer_subject_id=BUYER)
    first = _row(conn)
    other = _row(conn, "own-2")
    assert first[1] == "item:item-1"
    assert first[2] == SELLER
    assert first[5] == BUYER
    assert first[8] == "pending_transfer"
    assert other[1] == "item:item-2"
    assert other[2] == OTHER
    assert other[3] == "service_principal"
    assert other[5] == ""
    assert other[6] == "event-2"
    assert other[7] == 50
    assert other[8] == "active"
    assert conn.execute("SELECT COUNT(*) FROM live_ownership").fetchone()[0] == 2
