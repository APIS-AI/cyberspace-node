"""Store one live_escrow row after check_escrow_transition accepts it."""

from __future__ import annotations

import json
import sqlite3

from sprawl_trade_escrow import TradeEscrowError, check_escrow_transition


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_escrow (
            escrow_id TEXT PRIMARY KEY,
            sale_id TEXT NOT NULL,
            owner_subject_id TEXT NOT NULL,
            escrow_agent_subject_id TEXT NOT NULL,
            asset_refs TEXT NOT NULL,
            payment_ref TEXT NOT NULL,
            status TEXT NOT NULL,
            custody_subject_id TEXT NOT NULL,
            custody_history TEXT NOT NULL,
            opened_at INTEGER NOT NULL,
            expires_at INTEGER NOT NULL
        )
        """
    )


def _table_ready(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table' AND name = 'live_escrow'
        """
    ).fetchone()
    return found is not None


def _stored(conn: sqlite3.Connection, escrow_id: str) -> tuple | None:
    if not _table_ready(conn):
        return None
    return conn.execute(
        """
        SELECT sale_id, owner_subject_id, escrow_agent_subject_id,
               asset_refs, status, custody_history, opened_at, expires_at
        FROM live_escrow
        WHERE escrow_id = ?
        """,
        (escrow_id,),
    ).fetchone()


def _accepted(
    *,
    escrow_id: str,
    sale_id: str,
    owner_subject_id: str,
    escrow_agent_subject_id: str,
    asset_refs: list[str],
    payment_ref: str,
    from_status: str,
    to_status: str,
    custody_subject_id: str,
    prior_custody: list[str],
    opened_at: int,
    expires_at: int,
    holds_sol: bool,
    sol_in_escrow: int,
    writes_balance: bool,
    rewrites_history: bool,
    transfers_ownership: bool,
) -> dict[str, object]:
    return check_escrow_transition(
        escrow_id=escrow_id,
        sale_id=sale_id,
        owner_subject_id=owner_subject_id,
        escrow_agent_subject_id=escrow_agent_subject_id,
        asset_refs=asset_refs,
        payment_ref=payment_ref,
        from_status=from_status,
        to_status=to_status,
        custody_subject_id=custody_subject_id,
        prior_custody=prior_custody,
        opened_at=opened_at,
        expires_at=expires_at,
        holds_sol=holds_sol,
        sol_in_escrow=sol_in_escrow,
        writes_balance=writes_balance,
        rewrites_history=rewrites_history,
        transfers_ownership=transfers_ownership,
    )


def store_escrow(
    conn: sqlite3.Connection,
    *,
    escrow_id: str,
    sale_id: str,
    owner_subject_id: str,
    escrow_agent_subject_id: str,
    asset_refs: list[str],
    payment_ref: str,
    from_status: str,
    to_status: str,
    custody_subject_id: str,
    opened_at: int,
    expires_at: int,
    holds_sol: bool = False,
    sol_in_escrow: int = 0,
    writes_balance: bool = False,
    rewrites_history: bool = False,
    transfers_ownership: bool = False,
) -> dict[str, object]:
    existing = _stored(conn, escrow_id)
    if existing is None:
        if from_status != "escrow_offered":
            raise TradeEscrowError("escrow_missing")
        accepted = _accepted(
            escrow_id=escrow_id,
            sale_id=sale_id,
            owner_subject_id=owner_subject_id,
            escrow_agent_subject_id=escrow_agent_subject_id,
            asset_refs=asset_refs,
            payment_ref=payment_ref,
            from_status=from_status,
            to_status=to_status,
            custody_subject_id=custody_subject_id,
            prior_custody=[owner_subject_id],
            opened_at=opened_at,
            expires_at=expires_at,
            holds_sol=holds_sol,
            sol_in_escrow=sol_in_escrow,
            writes_balance=writes_balance,
            rewrites_history=rewrites_history,
            transfers_ownership=transfers_ownership,
        )
        ensure_schema(conn)
        conn.execute(
            """
            INSERT INTO live_escrow (
                escrow_id, sale_id, owner_subject_id, escrow_agent_subject_id,
                asset_refs, payment_ref, status, custody_subject_id,
                custody_history, opened_at, expires_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                accepted["escrow_id"],
                accepted["sale_id"],
                accepted["owner_subject_id"],
                accepted["escrow_agent_subject_id"],
                json.dumps(list(accepted["asset_refs"])),
                accepted["payment_ref"],
                accepted["status"],
                accepted["custody_subject_id"],
                json.dumps(accepted["custody_history"]),
                accepted["opened_at"],
                accepted["expires_at"],
            ),
        )
        return accepted

    (
        stored_sale,
        stored_owner,
        stored_agent,
        stored_assets,
        stored_status,
        stored_history,
        stored_opened,
        stored_expires,
    ) = existing
    if from_status != stored_status:
        raise TradeEscrowError("status_mismatch")
    if (
        sale_id != stored_sale
        or owner_subject_id != stored_owner
        or escrow_agent_subject_id != stored_agent
        or asset_refs != json.loads(stored_assets)
        or opened_at != stored_opened
        or expires_at != stored_expires
    ):
        raise TradeEscrowError("escrow_mismatch")

    accepted = _accepted(
        escrow_id=escrow_id,
        sale_id=sale_id,
        owner_subject_id=owner_subject_id,
        escrow_agent_subject_id=escrow_agent_subject_id,
        asset_refs=asset_refs,
        payment_ref=payment_ref,
        from_status=from_status,
        to_status=to_status,
        custody_subject_id=custody_subject_id,
        prior_custody=json.loads(stored_history),
        opened_at=opened_at,
        expires_at=expires_at,
        holds_sol=holds_sol,
        sol_in_escrow=sol_in_escrow,
        writes_balance=writes_balance,
        rewrites_history=rewrites_history,
        transfers_ownership=transfers_ownership,
    )
    updated = conn.execute(
        """
        UPDATE live_escrow
        SET status = ?,
            custody_subject_id = ?,
            custody_history = ?,
            payment_ref = ?
        WHERE escrow_id = ? AND status = ?
        """,
        (
            accepted["status"],
            accepted["custody_subject_id"],
            json.dumps(accepted["custody_history"]),
            accepted["payment_ref"],
            escrow_id,
            stored_status,
        ),
    )
    if updated.rowcount != 1:
        raise TradeEscrowError("escrow_missing")
    return accepted
