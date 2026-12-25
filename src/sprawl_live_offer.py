"""Store one live offer row.

Offer rules stay in sprawl_trade_offer. This module does not copy them and it
does not call Solana. A refusal writes nothing.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_trade_offer import (
    TradeOfferError,
    check_offer_accept,
    check_offer_expire,
    check_offer_open,
    check_offer_reject,
)

# Non-empty stand-in so a missing row still reaches from_status "" and raises
# not_open, instead of failing the id check first.
_ABSENT_SUBJECT = "absent"


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_offer (
            offer_id TEXT PRIMARY KEY,
            offeror_subject_id TEXT NOT NULL,
            counterparty_subject_id TEXT NOT NULL,
            owner_subject_id TEXT NOT NULL,
            offered_asset_refs TEXT NOT NULL,
            requested_asset_refs TEXT NOT NULL,
            payment TEXT NOT NULL,
            listed_price INTEGER,
            status TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            expires_at INTEGER NOT NULL,
            accepted_at INTEGER
        )
        """
    )


def _stored_offer(
    conn: sqlite3.Connection, offer_id: str
) -> tuple[str, str, int] | None:
    present = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_offer'
        """
    ).fetchone()
    if present is None:
        return None
    row = conn.execute(
        """
        SELECT offeror_subject_id, status, expires_at
        FROM live_offer
        WHERE offer_id = ?
        """,
        (offer_id,),
    ).fetchone()
    if row is None:
        return None
    return (row[0], row[1], row[2])


def _require_update(cursor: sqlite3.Cursor) -> None:
    if cursor.rowcount != 1:
        raise TradeOfferError("not_open")


def open_offer(
    conn: sqlite3.Connection,
    *,
    offer_id: str,
    offeror_subject_id: str,
    counterparty_subject_id: str,
    offered_asset_refs: list[str],
    requested_asset_refs: list[str],
    payment: str,
    status: str,
    created_at: int,
    expires_at: int,
    listed_price: int | None = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    accepted = check_offer_open(
        offer_id=offer_id,
        offeror_subject_id=offeror_subject_id,
        counterparty_subject_id=counterparty_subject_id,
        offered_asset_refs=offered_asset_refs,
        requested_asset_refs=requested_asset_refs,
        payment=payment,
        listed_price=listed_price,
        status=status,
        created_at=created_at,
        expires_at=expires_at,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_offer (
            offer_id,
            offeror_subject_id,
            counterparty_subject_id,
            owner_subject_id,
            offered_asset_refs,
            requested_asset_refs,
            payment,
            listed_price,
            status,
            created_at,
            expires_at,
            accepted_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
        """,
        (
            accepted["offer_id"],
            accepted["offeror_subject_id"],
            accepted["counterparty_subject_id"],
            accepted["owner_subject_id"],
            json.dumps(accepted["offered_asset_refs"]),
            json.dumps(accepted["requested_asset_refs"]),
            accepted["payment"],
            accepted["listed_price"],
            accepted["status"],
            accepted["created_at"],
            accepted["expires_at"],
        ),
    )
    return accepted


def accept_offer(
    conn: sqlite3.Connection,
    *,
    offer_id: str,
    accepted_at: int,
    moves_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    stored = _stored_offer(conn, offer_id)
    if stored is None:
        check_offer_accept(
            offer_id=offer_id,
            from_status="",
            owner_subject_id=_ABSENT_SUBJECT,
            offeror_subject_id=_ABSENT_SUBJECT,
            accepted_at=accepted_at,
            expires_at=0,
            moves_sol=moves_sol,
            writes_balance=writes_balance,
        )
        raise TradeOfferError("not_open")
    offeror_subject_id, from_status, expires_at = stored
    accepted = check_offer_accept(
        offer_id=offer_id,
        from_status=from_status,
        owner_subject_id=offeror_subject_id,
        offeror_subject_id=offeror_subject_id,
        accepted_at=accepted_at,
        expires_at=expires_at,
        moves_sol=moves_sol,
        writes_balance=writes_balance,
    )
    cursor = conn.execute(
        """
        UPDATE live_offer
        SET status = ?, accepted_at = ?
        WHERE offer_id = ? AND status = ?
        """,
        (accepted["status"], accepted["accepted_at"], offer_id, from_status),
    )
    _require_update(cursor)
    return accepted


def reject_offer(
    conn: sqlite3.Connection,
    *,
    offer_id: str,
    writes_balance: bool = False,
) -> dict[str, object]:
    stored = _stored_offer(conn, offer_id)
    if stored is None:
        check_offer_reject(
            offer_id=offer_id,
            from_status="",
            owner_subject_id=_ABSENT_SUBJECT,
            offeror_subject_id=_ABSENT_SUBJECT,
            writes_balance=writes_balance,
        )
        raise TradeOfferError("not_open")
    offeror_subject_id, from_status, _expires_at = stored
    accepted = check_offer_reject(
        offer_id=offer_id,
        from_status=from_status,
        owner_subject_id=offeror_subject_id,
        offeror_subject_id=offeror_subject_id,
        writes_balance=writes_balance,
    )
    cursor = conn.execute(
        """
        UPDATE live_offer
        SET status = ?
        WHERE offer_id = ? AND status = ?
        """,
        (accepted["status"], offer_id, from_status),
    )
    _require_update(cursor)
    return accepted


def expire_offer(
    conn: sqlite3.Connection,
    *,
    offer_id: str,
    now: int,
) -> dict[str, object]:
    stored = _stored_offer(conn, offer_id)
    if stored is None:
        check_offer_expire(
            offer_id=offer_id,
            from_status="",
            owner_subject_id=_ABSENT_SUBJECT,
            offeror_subject_id=_ABSENT_SUBJECT,
            now=now,
            expires_at=0,
        )
        raise TradeOfferError("not_open")
    offeror_subject_id, from_status, expires_at = stored
    accepted = check_offer_expire(
        offer_id=offer_id,
        from_status=from_status,
        owner_subject_id=offeror_subject_id,
        offeror_subject_id=offeror_subject_id,
        now=now,
        expires_at=expires_at,
    )
    cursor = conn.execute(
        """
        UPDATE live_offer
        SET status = ?
        WHERE offer_id = ? AND status = ?
        """,
        (accepted["status"], offer_id, from_status),
    )
    _require_update(cursor)
    return accepted
