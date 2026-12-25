from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_offer as live
import sprawl_trade_offer as offer


OFFEROR = "alice"
COUNTERPARTY = "bob"


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-offer-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _open(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "offer_id": "offer-1",
        "offeror_subject_id": OFFEROR,
        "counterparty_subject_id": COUNTERPARTY,
        "offered_asset_refs": ["sword"],
        "requested_asset_refs": ["shield"],
        "payment": "none",
        "status": "offer_open",
        "created_at": 10,
        "expires_at": 20,
    }
    payload.update(overrides)
    return live.open_offer(conn, **payload)


def _row(conn: sqlite3.Connection, offer_id: str = "offer-1") -> tuple:
    found = conn.execute(
        """
        SELECT offer_id, offeror_subject_id, counterparty_subject_id,
               owner_subject_id, offered_asset_refs, requested_asset_refs,
               payment, listed_price, status, created_at, expires_at,
               accepted_at
        FROM live_offer
        WHERE offer_id = ?
        """,
        (offer_id,),
    ).fetchone()
    assert found is not None
    return found


def test_open_stores_the_accepted_offer() -> None:
    conn = _private()
    opened = _open(conn)
    assert opened["kind"] == "offer_open"
    assert opened["owner_subject_id"] == OFFEROR
    assert opened["offeror_subject_id"] == OFFEROR
    assert opened["event"] == "market.offer_created"
    assert opened["holds_sol"] is False
    assert opened["writes_balance"] is False
    assert opened["moves_sol"] is False
    assert _row(conn) == (
        "offer-1",
        OFFEROR,
        COUNTERPARTY,
        OFFEROR,
        '["sword"]',
        '["shield"]',
        "none",
        None,
        "offer_open",
        10,
        20,
        None,
    )
    tables = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]
    assert tables == ["live_offer"]
    columns = [info[1] for info in conn.execute("PRAGMA table_info(live_offer)")]
    assert columns == [
        "offer_id",
        "offeror_subject_id",
        "counterparty_subject_id",
        "owner_subject_id",
        "offered_asset_refs",
        "requested_asset_refs",
        "payment",
        "listed_price",
        "status",
        "created_at",
        "expires_at",
        "accepted_at",
    ]
    joined = " ".join(columns)
    for banned in ("escrow", "hold", "lamport", "balance", "fee"):
        assert banned not in joined


def test_a_priced_offer_stores_the_terms() -> None:
    conn = _private()
    opened = _open(conn, payment="sol", listed_price=5)
    assert opened["listed_price"] == 5
    assert opened["holds_sol"] is False
    assert opened["writes_balance"] is False
    assert opened["moves_sol"] is False
    row = _row(conn)
    assert row[6] == "sol"
    assert row[7] == 5
    assert row[3] == OFFEROR


def test_a_refused_open_writes_nothing() -> None:
    conn = _private()
    try:
        _open(conn, holds_sol=True)
    except offer.TradeOfferError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    names = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    ]
    assert names == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    for code, overrides in (
        ("holds_sol", {"holds_sol": True}),
        ("same_party", {"counterparty_subject_id": OFFEROR}),
        ("empty_offer", {"offered_asset_refs": [], "requested_asset_refs": []}),
        ("server_balance", {"writes_balance": True}),
    ):
        try:
            _open(conn, **overrides)
        except offer.TradeOfferError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_offer").fetchone()[0] == 0


def test_accept_stores_the_time_and_leaves_the_owner() -> None:
    conn = _private()
    _open(conn)
    accepted = live.accept_offer(conn, offer_id="offer-1", accepted_at=15)
    assert accepted["status"] == "offer_accepted"
    assert accepted["owner_subject_id"] == OFFEROR
    assert accepted["offeror_subject_id"] == OFFEROR
    assert accepted["accepted_at"] == 15
    assert accepted["moves_sol"] is False
    assert accepted["holds_sol"] is False
    assert accepted["writes_balance"] is False
    assert accepted["deleted"] is False
    row = _row(conn)
    assert row[1] == OFFEROR
    assert row[3] == OFFEROR
    assert row[4] == '["sword"]'
    assert row[8] == "offer_accepted"
    assert row[10] == 20
    assert row[11] == 15
    assert conn.execute("SELECT COUNT(*) FROM live_offer").fetchone()[0] == 1


def test_accept_uses_the_stored_window() -> None:
    conn = _private()
    _open(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.accept_offer(conn, offer_id="offer-1", accepted_at=20)
    except offer.TradeOfferError as exc:
        assert exc.code == "expired"
    else:
        raise AssertionError("expired")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[8] == "offer_open"
    assert _row(conn)[11] is None


def test_a_second_accept_leaves_the_accepted_row() -> None:
    conn = _private()
    _open(conn)
    live.accept_offer(conn, offer_id="offer-1", accepted_at=15)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.accept_offer(conn, offer_id="offer-1", accepted_at=16)
    except offer.TradeOfferError as exc:
        assert exc.code == "not_open"
    else:
        raise AssertionError("not_open")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[8] == "offer_accepted"
    assert _row(conn)[11] == 15


def test_a_refused_accept_leaves_the_open_row() -> None:
    conn = _private()
    _open(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.accept_offer(
            conn,
            offer_id="offer-1",
            accepted_at=15,
            moves_sol=True,
        )
    except offer.TradeOfferError as exc:
        assert exc.code == "sol_not_moved"
    else:
        raise AssertionError("sol_not_moved")
    try:
        live.accept_offer(
            conn,
            offer_id="offer-1",
            accepted_at=15,
            writes_balance=True,
        )
    except offer.TradeOfferError as exc:
        assert exc.code == "server_balance"
    else:
        raise AssertionError("server_balance")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[8] == "offer_open"


def test_reject_keeps_the_row() -> None:
    conn = _private()
    _open(conn)
    rejected = live.reject_offer(conn, offer_id="offer-1")
    assert rejected["status"] == "offer_rejected"
    assert rejected["owner_subject_id"] == OFFEROR
    assert rejected["deleted"] is False
    assert rejected["moves_sol"] is False
    assert rejected["writes_balance"] is False
    row = _row(conn)
    assert row[3] == OFFEROR
    assert row[8] == "offer_rejected"
    assert row[11] is None
    assert conn.execute("SELECT COUNT(*) FROM live_offer").fetchone()[0] == 1
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.reject_offer(conn, offer_id="offer-1", writes_balance=True)
    except offer.TradeOfferError as exc:
        assert exc.code == "server_balance"
    else:
        raise AssertionError("server_balance")
    try:
        live.accept_offer(conn, offer_id="offer-1", accepted_at=15)
    except offer.TradeOfferError as exc:
        assert exc.code == "not_open"
    else:
        raise AssertionError("not_open")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_expire_keeps_the_row() -> None:
    conn = _private()
    _open(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.expire_offer(conn, offer_id="offer-1", now=19)
    except offer.TradeOfferError as exc:
        assert exc.code == "not_expired"
    else:
        raise AssertionError("not_expired")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    expired = live.expire_offer(conn, offer_id="offer-1", now=20)
    assert expired["status"] == "offer_expired"
    assert expired["owner_subject_id"] == OFFEROR
    assert expired["deleted"] is False
    assert expired["event"] == "market.offer_expired"
    assert expired["moves_sol"] is False
    row = _row(conn)
    assert row[3] == OFFEROR
    assert row[8] == "offer_expired"
    assert row[10] == 20
    assert row[11] is None
    assert conn.execute("SELECT COUNT(*) FROM live_offer").fetchone()[0] == 1


def test_a_missing_offer_writes_nothing() -> None:
    conn = _private()
    for call in (
        lambda: live.accept_offer(conn, offer_id="offer-1", accepted_at=15),
        lambda: live.reject_offer(conn, offer_id="offer-1"),
        lambda: live.expire_offer(conn, offer_id="offer-1", now=20),
    ):
        try:
            call()
        except offer.TradeOfferError as exc:
            assert exc.code == "not_open"
        else:
            raise AssertionError("not_open")
    names = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    ]
    assert names == []


def test_two_open_offers_stay_separate() -> None:
    conn = _private()
    _open(conn)
    second = _open(
        conn,
        offer_id="offer-2",
        offered_asset_refs=["bow"],
        requested_asset_refs=[],
    )
    assert second["offer_id"] == "offer-2"
    assert second["requested_asset_refs"] == ()
    live.reject_offer(conn, offer_id="offer-2")
    assert _row(conn, "offer-1")[8] == "offer_open"
    assert _row(conn, "offer-2")[8] == "offer_rejected"
    assert _row(conn, "offer-2")[5] == "[]"
    assert conn.execute("SELECT COUNT(*) FROM live_offer").fetchone()[0] == 2
