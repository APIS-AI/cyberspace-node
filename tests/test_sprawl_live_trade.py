from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_trade as trade
import sprawl_trade_listing as listing


SELLER = "seller-1"
OTHER = "seller-2"


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-trade-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _open(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "listing_id": "list-1",
        "seller_subject_id": SELLER,
        "asset_refs": ["chair"],
        "payment": "none",
        "status": "listing_open",
        "created_at": 1_000,
        "expires_at": 2_000,
    }
    payload.update(overrides)
    return trade.open_listing(conn, **payload)


def _row(conn: sqlite3.Connection, listing_id: str = "list-1") -> tuple:
    found = conn.execute(
        """
        SELECT listing_id, seller_subject_id, owner_subject_id, asset_refs,
               payment, listed_price, listing_wallet, status, created_at, expires_at
        FROM live_listing
        WHERE listing_id = ?
        """,
        (listing_id,),
    ).fetchone()
    assert found is not None
    return found


def test_open_stores_the_accepted_listing() -> None:
    conn = _private()
    opened = _open(conn)
    assert opened["kind"] == "listing_open"
    assert opened["owner_subject_id"] == SELLER
    assert opened["event"] == "market.listing_created"
    assert opened["holds_sol"] is False
    assert opened["holds_price"] is False
    assert opened["writes_balance"] is False
    assert _row(conn) == (
        "list-1",
        SELLER,
        SELLER,
        '["chair"]',
        "none",
        None,
        None,
        "listing_open",
        1_000,
        2_000,
    )


def test_a_refused_open_writes_nothing() -> None:
    conn = _private()
    trade.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _open(conn, holds_price=True)
    except listing.TradeListingError as exc:
        assert exc.code == "price_held"
    else:
        raise AssertionError("price_held")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_listing").fetchone()[0] == 0


def test_cancel_leaves_the_owner_in_place() -> None:
    conn = _private()
    _open(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        trade.cancel_listing(
            conn,
            listing_id="list-1",
            seller_subject_id=OTHER,
        )
    except listing.TradeListingError as exc:
        assert exc.code == "owner_changed"
    else:
        raise AssertionError("owner_changed")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    cancelled = trade.cancel_listing(
        conn,
        listing_id="list-1",
        seller_subject_id=SELLER,
    )
    assert cancelled["status"] == "listing_cancelled"
    assert cancelled["owner_subject_id"] == SELLER
    assert cancelled["deleted"] is False
    row = _row(conn)
    assert row[1] == SELLER
    assert row[2] == SELLER
    assert row[7] == "listing_cancelled"
    tables = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]
    assert tables == ["live_listing"]
    columns = [info[1] for info in conn.execute("PRAGMA table_info(live_listing)")]
    assert columns == [
        "listing_id",
        "seller_subject_id",
        "owner_subject_id",
        "asset_refs",
        "payment",
        "listed_price",
        "listing_wallet",
        "status",
        "created_at",
        "expires_at",
    ]
    joined = " ".join(columns)
    for banned in ("escrow", "hold", "lamport", "balance", "fee"):
        assert banned not in joined
