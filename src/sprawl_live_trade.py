"""Store one live listing row.

protocol/specs/SPRAWL_TRADE_AND_MARKET_SPEC_V1.md sections 4.1, 11, 12, and 15.
Opening calls check_listing_open and, only after that accepts, inserts one
live_listing row. Cancelling calls check_listing_cancel and, only after that
accepts, marks that row cancelled. The owner column is not updated. The row
stays visible. sale_funded is not a credit. This module does not escrow, does
not hold a price, has no lamport, balance, or fee column, and does not call
Solana. The node runtime reaches this store through sprawl_live_records.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_trade_listing import check_listing_cancel, check_listing_open


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_listing table and no other table."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_listing (
            listing_id TEXT PRIMARY KEY,
            seller_subject_id TEXT NOT NULL,
            owner_subject_id TEXT NOT NULL,
            asset_refs TEXT NOT NULL,
            payment TEXT NOT NULL,
            listed_price INTEGER,
            listing_wallet TEXT,
            status TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            expires_at INTEGER NOT NULL
        )
        """
    )


def open_listing(
    conn: sqlite3.Connection,
    *,
    listing_id: str,
    seller_subject_id: str,
    asset_refs: list[str],
    payment: str,
    status: str,
    created_at: int,
    expires_at: int,
    listed_price: int | None = None,
    listing_wallet: str | None = None,
    identity_wallet: str | None = None,
    holds_price: bool = False,
    writes_balance: bool = False,
    stores_signature: bool = False,
) -> dict[str, object]:
    """Insert the listing the open check accepted. A refusal writes nothing."""
    accepted = check_listing_open(
        listing_id=listing_id,
        seller_subject_id=seller_subject_id,
        asset_refs=asset_refs,
        payment=payment,
        listed_price=listed_price,
        listing_wallet=listing_wallet,
        identity_wallet=identity_wallet,
        status=status,
        created_at=created_at,
        expires_at=expires_at,
        holds_price=holds_price,
        writes_balance=writes_balance,
        stores_signature=stores_signature,
    )
    ensure_schema(conn)
    assets = accepted["asset_refs"]
    conn.execute(
        """
        INSERT INTO live_listing (
            listing_id,
            seller_subject_id,
            owner_subject_id,
            asset_refs,
            payment,
            listed_price,
            listing_wallet,
            status,
            created_at,
            expires_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            accepted["listing_id"],
            accepted["seller_subject_id"],
            accepted["owner_subject_id"],
            json.dumps(list(assets) if isinstance(assets, tuple) else assets),
            accepted["payment"],
            accepted["listed_price"],
            accepted["listing_wallet"],
            accepted["status"],
            accepted["created_at"],
            accepted["expires_at"],
        ),
    )
    return accepted


def cancel_listing(
    conn: sqlite3.Connection,
    *,
    listing_id: str,
    seller_subject_id: str,
    hands_item_over: bool = False,
    writes_balance: bool = False,
    holds_price: bool = False,
) -> dict[str, object]:
    """Mark the stored row cancelled. The owner column stays as it is."""
    stored = _stored(conn, listing_id)
    accepted = check_listing_cancel(
        listing_id=listing_id,
        seller_subject_id=seller_subject_id,
        from_status=stored[0],
        owner_subject_id=stored[1],
        hands_item_over=hands_item_over,
        writes_balance=writes_balance,
        holds_price=holds_price,
    )
    conn.execute(
        "UPDATE live_listing SET status = ? WHERE listing_id = ?",
        (accepted["status"], accepted["listing_id"]),
    )
    return accepted


def _stored(conn: sqlite3.Connection, listing_id: str) -> tuple[str, str]:
    ready = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_listing'
        """
    ).fetchone()
    if ready is None:
        return "", ""
    row = conn.execute(
        """
        SELECT status, owner_subject_id
        FROM live_listing
        WHERE listing_id = ?
        """,
        (listing_id,),
    ).fetchone()
    if row is None:
        return "", ""
    return str(row[0]), str(row[1])
