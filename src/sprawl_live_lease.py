"""Store one live_lease row after the lease check accepts it.

Ownership, assets, scope, and the term stay as accepted at start.
Ending updates status, possession, and the recall block only.
This module does not open an HTTP route, check a login, call Solana,
or hold SOL.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_trade_lease import TradeLeaseError, check_lease_end, check_lease_start


def _table_exists(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'live_lease'"
    ).fetchone()
    return found is not None


def _bit(value: object) -> int:
    return 1 if value else 0


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_lease (
            lease_id TEXT PRIMARY KEY,
            owner_subject_id TEXT NOT NULL,
            lessee_subject_id TEXT NOT NULL,
            asset_refs TEXT NOT NULL,
            lease_scope TEXT NOT NULL,
            status TEXT NOT NULL,
            started_at INTEGER NOT NULL,
            expires_at INTEGER NOT NULL,
            recall_blocked INTEGER NOT NULL,
            blocking_lease_id TEXT NOT NULL,
            possession_subject_id TEXT NOT NULL,
            ended_at INTEGER
        )
        """
    )


def start_lease(
    conn: sqlite3.Connection,
    *,
    lease_id: str,
    owner_subject_id: str,
    lessee_subject_id: str,
    asset_refs: list[str],
    lease_scope: str,
    status: str,
    started_at: int,
    expires_at: int,
    recall_blocked: bool,
    possession_subject_id: str,
    parcel_rent: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    transfers_ownership: bool = False,
) -> dict[str, object]:
    if _table_exists(conn):
        found = conn.execute(
            "SELECT 1 FROM live_lease WHERE lease_id = ?",
            (lease_id,),
        ).fetchone()
        if found is not None:
            raise TradeLeaseError("status_mismatch")
    accepted = check_lease_start(
        lease_id=lease_id,
        owner_subject_id=owner_subject_id,
        lessee_subject_id=lessee_subject_id,
        asset_refs=asset_refs,
        lease_scope=lease_scope,
        status=status,
        started_at=started_at,
        expires_at=expires_at,
        recall_blocked=recall_blocked,
        possession_subject_id=possession_subject_id,
        parcel_rent=parcel_rent,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        transfers_ownership=transfers_ownership,
    )
    ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_lease (
            lease_id,
            owner_subject_id,
            lessee_subject_id,
            asset_refs,
            lease_scope,
            status,
            started_at,
            expires_at,
            recall_blocked,
            blocking_lease_id,
            possession_subject_id,
            ended_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
        """,
        (
            accepted["lease_id"],
            accepted["owner_subject_id"],
            accepted["lessee_subject_id"],
            json.dumps(list(accepted["asset_refs"])),
            accepted["lease_scope"],
            accepted["status"],
            accepted["started_at"],
            accepted["expires_at"],
            _bit(accepted["recall_blocked"]),
            accepted["blocking_lease_id"],
            accepted["possession_subject_id"],
        ),
    )
    return accepted


def end_lease(
    conn: sqlite3.Connection,
    *,
    lease_id: str,
    ended_at: int,
    possession_subject_id: str,
    recall_blocked: bool,
    writes_balance: bool = False,
    transfers_ownership: bool = False,
    holds_sol: bool = False,
) -> dict[str, object]:
    row = None
    if _table_exists(conn):
        row = conn.execute(
            """
            SELECT owner_subject_id, lessee_subject_id, status, expires_at
            FROM live_lease
            WHERE lease_id = ?
            """,
            (lease_id,),
        ).fetchone()
    if row is None:
        check_lease_end(
            lease_id=lease_id,
            owner_subject_id="absent-owner",
            lessee_subject_id="absent-lessee",
            from_status="",
            ended_at=ended_at,
            expires_at=0,
            possession_subject_id=possession_subject_id,
            recall_blocked=recall_blocked,
            holds_sol=holds_sol,
            writes_balance=writes_balance,
            transfers_ownership=transfers_ownership,
        )
        raise TradeLeaseError("not_open")
    stored_owner, stored_lessee, from_status, stored_expires_at = row
    accepted = check_lease_end(
        lease_id=lease_id,
        owner_subject_id=stored_owner,
        lessee_subject_id=stored_lessee,
        from_status=from_status,
        ended_at=ended_at,
        expires_at=stored_expires_at,
        possession_subject_id=possession_subject_id,
        recall_blocked=recall_blocked,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        transfers_ownership=transfers_ownership,
    )
    cursor = conn.execute(
        """
        UPDATE live_lease
        SET status = ?,
            ended_at = ?,
            possession_subject_id = ?,
            recall_blocked = ?,
            blocking_lease_id = ?
        WHERE lease_id = ? AND status = ?
        """,
        (
            accepted["status"],
            accepted["ended_at"],
            accepted["possession_subject_id"],
            _bit(accepted["recall_blocked"]),
            accepted["blocking_lease_id"],
            lease_id,
            from_status,
        ),
    )
    if cursor.rowcount != 1:
        raise TradeLeaseError("not_open")
    return accepted
