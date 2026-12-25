"""Store one live_custody row after a custody transition is accepted."""

from __future__ import annotations

import sqlite3

from sprawl_custody import CustodyError, check_custody_transition

_TERMINAL_STATES = frozenset({"released", "expired", "defaulted", "disputed"})

_SCHEMA = """
CREATE TABLE IF NOT EXISTS live_custody (
    custody_id TEXT PRIMARY KEY,
    asset_ref TEXT NOT NULL,
    owner_subject_id TEXT NOT NULL,
    custodian_subject_id TEXT NOT NULL,
    custodian_subject_type TEXT NOT NULL,
    beneficiary_subject_id TEXT NOT NULL,
    release_condition_type TEXT NOT NULL,
    release_reason TEXT NOT NULL,
    record_state TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    accepted_at INTEGER
)
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(_SCHEMA)


def _table_exists(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'live_custody'"
    ).fetchone()
    return found is not None


def _accepted_bit(value: object) -> int:
    return 1 if value is True else 0


def _load_row(conn: sqlite3.Connection, custody_id: str):
    if not _table_exists(conn):
        return None
    return conn.execute(
        """
        SELECT custody_id, asset_ref, owner_subject_id, custodian_subject_id,
               custodian_subject_type, beneficiary_subject_id,
               release_condition_type, release_reason, record_state, accepted,
               accepted_at
        FROM live_custody
        WHERE custody_id = ?
        """,
        (custody_id,),
    ).fetchone()


def _other_row_active(
    conn: sqlite3.Connection,
    asset_ref: object,
    custody_id: object,
) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM live_custody
        WHERE asset_ref = ?
          AND record_state = 'active'
          AND custody_id != ?
        """,
        (asset_ref, custody_id),
    ).fetchone()
    return found is not None


def _transition(
    *,
    custody_id: str,
    asset_ref: str,
    owner_subject_id: str,
    custodian_subject_id: str,
    custodian_subject_type: str,
    beneficiary_subject_id: str,
    release_condition_type: str,
    release_reason: str,
    record_state: str,
    accepted: bool,
    accepted_at: int | None,
    two_active: bool,
    owner_changed: bool,
    item_deleted: bool,
    holds_sol: bool,
    writes_balance: bool,
) -> dict[str, object]:
    return check_custody_transition(
        custody_id=custody_id,
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        custodian_subject_id=custodian_subject_id,
        custodian_subject_type=custodian_subject_type,
        beneficiary_subject_id=beneficiary_subject_id,
        release_condition_type=release_condition_type,
        release_reason=release_reason,
        record_state=record_state,
        accepted=accepted,
        accepted_at=accepted_at,
        two_active=two_active,
        owner_changed=owner_changed,
        item_deleted=item_deleted,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )


def _insert(conn: sqlite3.Connection, accepted_record: dict[str, object]) -> None:
    ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_custody (
            custody_id,
            asset_ref,
            owner_subject_id,
            custodian_subject_id,
            custodian_subject_type,
            beneficiary_subject_id,
            release_condition_type,
            release_reason,
            record_state,
            accepted,
            accepted_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            accepted_record["custody_id"],
            accepted_record["asset_ref"],
            accepted_record["owner_subject_id"],
            accepted_record["custodian_subject_id"],
            accepted_record["custodian_subject_type"],
            accepted_record["beneficiary_subject_id"],
            accepted_record["release_condition_type"],
            accepted_record["release_reason"],
            accepted_record["record_state"],
            _accepted_bit(accepted_record["accepted"]),
            accepted_record["accepted_at"],
        ),
    )


def store_custody(
    conn: sqlite3.Connection,
    *,
    custody_id: str,
    asset_ref: str,
    owner_subject_id: str,
    custodian_subject_id: str,
    custodian_subject_type: str,
    beneficiary_subject_id: str,
    release_condition_type: str,
    release_reason: str,
    record_state: str,
    accepted: bool,
    accepted_at: int | None,
    two_active: bool = False,
    owner_changed: bool = False,
    item_deleted: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
) -> dict[str, object]:
    row = _load_row(conn, custody_id)
    if row is None:
        accepted_record = _transition(
            custody_id=custody_id,
            asset_ref=asset_ref,
            owner_subject_id=owner_subject_id,
            custodian_subject_id=custodian_subject_id,
            custodian_subject_type=custodian_subject_type,
            beneficiary_subject_id=beneficiary_subject_id,
            release_condition_type=release_condition_type,
            release_reason=release_reason,
            record_state=record_state,
            accepted=accepted,
            accepted_at=accepted_at,
            two_active=two_active,
            owner_changed=owner_changed,
            item_deleted=item_deleted,
            holds_sol=holds_sol,
            writes_balance=writes_balance,
        )
        if (
            accepted_record["record_state"] == "active"
            and _table_exists(conn)
            and _other_row_active(
                conn,
                accepted_record["asset_ref"],
                accepted_record["custody_id"],
            )
        ):
            raise CustodyError("two_custody")
        _insert(conn, accepted_record)
        return accepted_record

    (
        stored_custody_id,
        stored_asset_ref,
        stored_owner,
        stored_custodian,
        stored_custodian_type,
        stored_beneficiary,
        _stored_condition,
        _stored_reason,
        stored_state,
        _stored_accepted,
        _stored_accepted_at,
    ) = row

    if stored_state in _TERMINAL_STATES:
        raise CustodyError("status_mismatch")
    if (
        asset_ref != stored_asset_ref
        or owner_subject_id != stored_owner
        or custodian_subject_id != stored_custodian
        or beneficiary_subject_id != stored_beneficiary
        or custodian_subject_type != stored_custodian_type
    ):
        raise CustodyError("custody_mismatch")
    if record_state == stored_state:
        raise CustodyError("status_mismatch")
    if stored_state == "active" and record_state == "offered":
        raise CustodyError("status_mismatch")
    if stored_state == "offered" and record_state == "released":
        raise CustodyError("status_mismatch")
    if record_state == "active" and _other_row_active(
        conn, stored_asset_ref, stored_custody_id
    ):
        raise CustodyError("two_custody")

    accepted_record = _transition(
        custody_id=custody_id,
        asset_ref=asset_ref,
        owner_subject_id=owner_subject_id,
        custodian_subject_id=custodian_subject_id,
        custodian_subject_type=custodian_subject_type,
        beneficiary_subject_id=beneficiary_subject_id,
        release_condition_type=release_condition_type,
        release_reason=release_reason,
        record_state=record_state,
        accepted=accepted,
        accepted_at=accepted_at,
        two_active=two_active,
        owner_changed=owner_changed,
        item_deleted=item_deleted,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
    )
    conn.execute(
        """
        UPDATE live_custody
        SET release_condition_type = ?,
            release_reason = ?,
            record_state = ?,
            accepted = ?,
            accepted_at = ?
        WHERE custody_id = ?
          AND record_state = ?
          AND asset_ref = ?
          AND owner_subject_id = ?
          AND custodian_subject_id = ?
          AND custodian_subject_type = ?
          AND beneficiary_subject_id = ?
        """,
        (
            accepted_record["release_condition_type"],
            accepted_record["release_reason"],
            accepted_record["record_state"],
            _accepted_bit(accepted_record["accepted"]),
            accepted_record["accepted_at"],
            stored_custody_id,
            stored_state,
            stored_asset_ref,
            stored_owner,
            stored_custodian,
            stored_custodian_type,
            stored_beneficiary,
        ),
    )
    changed = conn.execute("SELECT changes()").fetchone()
    if changed is None or changed[0] != 1:
        raise CustodyError("custody_missing")
    return accepted_record
