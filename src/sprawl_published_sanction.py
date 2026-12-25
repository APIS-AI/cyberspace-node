"""A published sanction read.

The identity server writes ``canonical_sanctions``. This module answers a
published row. A missing table is no sanction. It does not create the table,
does not write a row, and does not load the identity tree.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any


class SanctionReadError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def wallet_banned(conn: sqlite3.Connection, solana_address: str, *, now: str) -> bool:
    address = _blank(solana_address)
    if address is None:
        return False
    return any(
        row["scope"] == "wallet_ban" and row["solana_address"] == address
        for row in _active(conn, now)
    )


def bridge_frozen(conn: sqlite3.Connection, identity_id: str, *, now: str) -> bool:
    return _frozen(conn, identity_id, scope="bridge_freeze", now=now)


def transfer_frozen(conn: sqlite3.Connection, identity_id: str, *, now: str) -> bool:
    return _frozen(conn, identity_id, scope="transfer_freeze", now=now)


def destination_allowed(
    conn: sqlite3.Connection,
    identity_id: str,
    destination: str,
    *,
    now: str,
) -> bool:
    identity = _blank(identity_id)
    if identity is None:
        return True
    target = _blank(destination)
    for row in _active(conn, now):
        if row["subject_identity_id"] != identity:
            continue
        if row["scope"] == "transfer_freeze":
            return False
        if row["scope"] != "restricted_destinations":
            continue
        if row["destination_count"] == 0 or target is None or target not in row["destinations"]:
            return False
    return True


def _frozen(
    conn: sqlite3.Connection,
    identity_id: str,
    *,
    scope: str,
    now: str,
) -> bool:
    identity = _blank(identity_id)
    if identity is None:
        return False
    for row in _active(conn, now):
        if row["subject_identity_id"] != identity:
            continue
        if row["scope"] == scope:
            return True
        if row["scope"] == "restricted_destinations" and row["destination_count"] == 0:
            return True
    return False


def _active(conn: sqlite3.Connection, now: str) -> list[dict[str, Any]]:
    if not _published(conn):
        return []
    moment = _parse_time(_required(now, "now"))
    previous = conn.row_factory
    conn.row_factory = sqlite3.Row
    try:
        lifted = {
            str(row["lifts_sanction_id"])
            for row in conn.execute(
                """
                SELECT lifts_sanction_id FROM canonical_sanctions
                WHERE action = 'lift' AND lifts_sanction_id IS NOT NULL
                """
            )
        }
        found = conn.execute(
            """
            SELECT * FROM canonical_sanctions
            WHERE action = 'issue'
            ORDER BY approved_at, sanction_id
            """
        ).fetchall()
    finally:
        conn.row_factory = previous
    rows = []
    for row in found:
        item = _row(row)
        if item["sanction_id"] in lifted:
            continue
        if _expired(item["expires_at"], moment):
            continue
        rows.append(item)
    return rows


def _published(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'canonical_sanctions'"
    ).fetchone()
    return found is not None


def _row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "sanction_id": row["sanction_id"],
        "subject_identity_id": row["subject_identity_id"],
        "solana_address": row["solana_address"],
        "scope": row["scope"],
        "destination_count": int(row["destination_count"]),
        "destinations": json.loads(row["destinations_json"]),
        "expires_at": row["expires_at"],
    }


def _expired(expires_at: str | None, now: datetime) -> bool:
    if expires_at is None:
        return False
    return _parse_time(expires_at) <= now


def _blank(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise SanctionReadError("invalid_subject")
    text = value.strip()
    return text or None


def _required(value: str, code: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SanctionReadError(code)
    return value.strip()


def _parse_time(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SanctionReadError("invalid_time") from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed
