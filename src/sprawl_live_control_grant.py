"""Store one live control grant after it is accepted, and record a revoke.

Control stays a permission record. This module does not move the asset,
open an HTTP route, check a login, call Solana, or hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_control_grant import ControlGrantError, check_control_grant, check_control_revoke


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_control_grant (
            control_grant_id TEXT PRIMARY KEY,
            asset_ref TEXT NOT NULL,
            grantee_subject_id TEXT NOT NULL,
            grantee_subject_type TEXT NOT NULL,
            grantor_subject_id TEXT NOT NULL,
            grantor_subject_type TEXT NOT NULL,
            control_scope TEXT NOT NULL,
            record_state TEXT NOT NULL,
            issued_at INTEGER NOT NULL,
            expires_at INTEGER,
            revoked_at INTEGER,
            revocation_reason TEXT NOT NULL
        )
        """
    )


def _table_ready(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table' AND name = 'live_control_grant'
        """
    ).fetchone()
    return found is not None


def _stored_grant(
    conn: sqlite3.Connection, control_grant_id: str
) -> tuple[str, str, str] | None:
    if not _table_ready(conn):
        return None
    row = conn.execute(
        """
        SELECT asset_ref, grantee_subject_id, record_state
        FROM live_control_grant
        WHERE control_grant_id = ?
        """,
        (control_grant_id,),
    ).fetchone()
    if row is None:
        return None
    return (row[0], row[1], row[2])


def store_grant(
    conn: sqlite3.Connection,
    *,
    control_grant_id: str,
    asset_ref: str,
    grantee_subject_id: str,
    grantee_subject_type: str,
    grantor_subject_id: str,
    grantor_subject_type: str,
    control_scope: str,
    record_state: str,
    issued_at: int,
    expires_at: int | None,
    possession_required: bool = False,
    owner_changed: bool = False,
    asset_destroyed: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    if _stored_grant(conn, control_grant_id) is not None:
        raise ControlGrantError("status_mismatch")
    accepted = check_control_grant(
        control_grant_id=control_grant_id,
        asset_ref=asset_ref,
        grantee_subject_id=grantee_subject_id,
        grantee_subject_type=grantee_subject_type,
        grantor_subject_id=grantor_subject_id,
        grantor_subject_type=grantor_subject_type,
        control_scope=control_scope,
        record_state=record_state,
        issued_at=issued_at,
        expires_at=expires_at,
        possession_required=possession_required,
        owner_changed=owner_changed,
        asset_destroyed=asset_destroyed,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_control_grant (
            control_grant_id,
            asset_ref,
            grantee_subject_id,
            grantee_subject_type,
            grantor_subject_id,
            grantor_subject_type,
            control_scope,
            record_state,
            issued_at,
            expires_at,
            revoked_at,
            revocation_reason
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, '')
        """,
        (
            accepted["control_grant_id"],
            accepted["asset_ref"],
            accepted["grantee_subject_id"],
            accepted["grantee_subject_type"],
            accepted["grantor_subject_id"],
            accepted["grantor_subject_type"],
            accepted["control_scope"],
            accepted["record_state"],
            accepted["issued_at"],
            accepted["expires_at"],
        ),
    )
    return accepted


def store_revoke(
    conn: sqlite3.Connection,
    *,
    control_grant_id: str,
    asset_ref: str,
    grantee_subject_id: str,
    record_state: str,
    revoked_at: int,
    revocation_reason: str,
    asset_moved: bool = False,
    owner_changed: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    stored = _stored_grant(conn, control_grant_id)
    if stored is None:
        check_control_revoke(
            control_grant_id=control_grant_id,
            asset_ref=asset_ref,
            grantee_subject_id=grantee_subject_id,
            record_state=record_state,
            revoked_at=revoked_at,
            revocation_reason=revocation_reason,
            asset_moved=asset_moved,
            owner_changed=owner_changed,
            holds_sol=holds_sol,
            writes_balance=writes_balance,
        )
        raise ControlGrantError("control_missing")
    stored_asset, stored_grantee, stored_state = stored
    if stored_state == "revoked":
        raise ControlGrantError("status_mismatch")
    if asset_ref != stored_asset or grantee_subject_id != stored_grantee:
        raise ControlGrantError("control_mismatch")
    accepted = check_control_revoke(
        control_grant_id=control_grant_id,
        asset_ref=asset_ref,
        grantee_subject_id=grantee_subject_id,
        record_state=record_state,
        revoked_at=revoked_at,
        revocation_reason=revocation_reason,
        asset_moved=asset_moved,
        owner_changed=owner_changed,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    updated = conn.execute(
        """
        UPDATE live_control_grant
        SET record_state = ?,
            revoked_at = ?,
            revocation_reason = ?
        WHERE control_grant_id = ?
          AND record_state = ?
          AND asset_ref = ?
          AND grantee_subject_id = ?
        """,
        (
            accepted["record_state"],
            accepted["revoked_at"],
            accepted["revocation_reason"],
            control_grant_id,
            stored_state,
            stored_asset,
            stored_grantee,
        ),
    )
    if updated.rowcount != 1:
        raise ControlGrantError("control_missing")
    return accepted
