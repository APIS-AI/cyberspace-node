"""Store one live parcel delete after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A parcel delete is written only after check_parcel_delete accepts it.
This module does not copy those rules.
The row records the object count and that the parcel would be deleted.
A parcel that still holds objects writes nothing.
The same count does not write again.
A different would-delete fact is history_rewrite and leaves the row.
A count that is not an int is not stored.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_objects import ParcelObjectError, check_parcel_delete

_TABLE = "live_parcel_delete"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_parcel_delete (
    object_count INTEGER NOT NULL,
    would_delete INTEGER NOT NULL,
    PRIMARY KEY (object_count)
)
"""

_INSERT = """
INSERT INTO live_parcel_delete (
    object_count, would_delete
) VALUES (?, ?)
"""

_READ = """
SELECT object_count, would_delete
FROM live_parcel_delete
WHERE object_count = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_parcel_delete table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_parcel_delete_no_update",
        """
        CREATE TRIGGER live_parcel_delete_no_update
        BEFORE UPDATE ON live_parcel_delete
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_parcel_delete_no_delete",
        """
        CREATE TRIGGER live_parcel_delete_no_delete
        BEFORE DELETE ON live_parcel_delete
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )


def _ensure_trigger(conn: sqlite3.Connection, name: str, sql: str) -> None:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND name = ?",
        (name,),
    ).fetchone()
    if found is None:
        conn.execute(sql)


def _table_exists(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (_TABLE,),
    ).fetchone()
    return found is not None


def _count(value: object) -> int | None:
    if type(value) is int:
        return value
    return None


def _fetch(conn: sqlite3.Connection, object_count: int) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (object_count,)).fetchone()


def _same(row: tuple[object, ...], object_count: int, would_delete: int) -> bool:
    return row[0] == object_count and row[1] == would_delete


def store_parcel_delete(
    conn: sqlite3.Connection,
    *,
    object_count: int,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one parcel delete. The same count does not write again."""
    accepted = check_parcel_delete(
        object_count=object_count,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    count = _count(object_count)
    if count is None:
        return accepted
    would_delete = accepted["would_delete"]
    if would_delete is not True:
        raise ParcelObjectError("history_rewrite")
    stored = _fetch(conn, count)
    if stored is not None:
        if _same(stored, count, 1):
            return accepted
        raise ParcelObjectError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (count, 1))
    return accepted
