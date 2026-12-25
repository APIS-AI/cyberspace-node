"""Store one live possession row after check_possession_change accepts it.

The table is live_possession. Ownership columns stay fixed after the first
store. This module does not open an HTTP route, check a login, call Solana,
or hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_possession import PossessionError, check_possession_change


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_possession (
            possession_id TEXT PRIMARY KEY,
            asset_ref TEXT NOT NULL,
            owner_subject_id TEXT NOT NULL,
            possessor_subject_id TEXT NOT NULL,
            possessor_subject_type TEXT NOT NULL,
            location_type TEXT NOT NULL,
            location_ref TEXT NOT NULL,
            record_state TEXT NOT NULL,
            effective_from INTEGER NOT NULL
        )
        """
    )


def _stored_identity(
    conn: sqlite3.Connection, possession_id: str
) -> tuple[str, str] | None:
    present = conn.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table' AND name = 'live_possession'
        """
    ).fetchone()
    if present is None:
        return None
    row = conn.execute(
        """
        SELECT asset_ref, owner_subject_id
        FROM live_possession
        WHERE possession_id = ?
        """,
        (possession_id,),
    ).fetchone()
    if row is None:
        return None
    return (row[0], row[1])


def _accept(
    *,
    possession_id: str,
    asset_ref: str,
    owner_subject_id: str,
    possessor_subject_id: str,
    possessor_subject_type: str,
    location_type: str,
    location_ref: str,
    record_state: str,
    effective_from: int,
    owner_changed: bool,
    item_deleted: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    return check_possession_change(
        possession_id=possession_id,
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        possessor_subject_id=possessor_subject_id,
        possessor_subject_type=possessor_subject_type,
        location_type=location_type,
        location_ref=location_ref,
        record_state=record_state,
        effective_from=effective_from,
        owner_changed=owner_changed,
        item_deleted=item_deleted,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )


def store_possession(
    conn: sqlite3.Connection,
    *,
    possession_id: str,
    asset_ref: str,
    owner_subject_id: str,
    possessor_subject_id: str,
    possessor_subject_type: str,
    location_type: str,
    location_ref: str,
    record_state: str,
    effective_from: int,
    owner_changed: bool = False,
    item_deleted: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    stored = _stored_identity(conn, possession_id)
    if stored is None:
        accepted = _accept(
            possession_id=possession_id,
            asset_ref=asset_ref,
            owner_subject_id=owner_subject_id,
            possessor_subject_id=possessor_subject_id,
            possessor_subject_type=possessor_subject_type,
            location_type=location_type,
            location_ref=location_ref,
            record_state=record_state,
            effective_from=effective_from,
            owner_changed=owner_changed,
            item_deleted=item_deleted,
            holds_sol=holds_sol,
            writes_balance=writes_balance,
        )
        ensure_schema(conn)
        conn.execute(
            """
            INSERT INTO live_possession (
                possession_id,
                asset_ref,
                owner_subject_id,
                possessor_subject_id,
                possessor_subject_type,
                location_type,
                location_ref,
                record_state,
                effective_from
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                accepted["possession_id"],
                accepted["asset_ref"],
                accepted["owner_subject_id"],
                accepted["possessor_subject_id"],
                accepted["possessor_subject_type"],
                accepted["location_type"],
                accepted["location_ref"],
                accepted["record_state"],
                accepted["effective_from"],
            ),
        )
        return accepted

    stored_asset, stored_owner = stored
    if asset_ref != stored_asset or owner_subject_id != stored_owner:
        raise PossessionError("possession_mismatch")

    accepted = _accept(
        possession_id=possession_id,
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        possessor_subject_id=possessor_subject_id,
        possessor_subject_type=possessor_subject_type,
        location_type=location_type,
        location_ref=location_ref,
        record_state=record_state,
        effective_from=effective_from,
        owner_changed=owner_changed,
        item_deleted=item_deleted,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    cursor = conn.execute(
        """
        UPDATE live_possession
        SET possessor_subject_id = ?,
            possessor_subject_type = ?,
            location_type = ?,
            location_ref = ?,
            record_state = ?,
            effective_from = ?
        WHERE possession_id = ?
          AND asset_ref = ?
          AND owner_subject_id = ?
        """,
        (
            accepted["possessor_subject_id"],
            accepted["possessor_subject_type"],
            accepted["location_type"],
            accepted["location_ref"],
            accepted["record_state"],
            accepted["effective_from"],
            possession_id,
            stored_asset,
            stored_owner,
        ),
    )
    if cursor.rowcount != 1:
        raise PossessionError("possession_missing")
    return accepted
