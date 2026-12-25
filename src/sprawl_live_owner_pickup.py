"""Store one live owner pickup after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An owner pickup is written only after check_owner_pickup accepts it.
This module does not copy those rules.
The row records the object kind, whether the walls are locked, that the
object was recovered, and that the return key was not used.
A locked wall writes nothing. Someone who does not own the object writes
nothing.
The same kind and lock do not write again.
A different recovery fact is history_rewrite and leaves the row.
A kind that is not a str is not stored. A lock flag that is not a bool
is not stored.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_objects import ParcelObjectError, check_owner_pickup

_TABLE = "live_owner_pickup"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_owner_pickup (
    object_kind TEXT NOT NULL,
    walls_locked INTEGER NOT NULL,
    recovered INTEGER NOT NULL,
    used_return_key INTEGER NOT NULL,
    PRIMARY KEY (object_kind, walls_locked)
)
"""

_INSERT = """
INSERT INTO live_owner_pickup (
    object_kind, walls_locked, recovered, used_return_key
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT object_kind, walls_locked, recovered, used_return_key
FROM live_owner_pickup
WHERE object_kind = ? AND walls_locked = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_owner_pickup table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_owner_pickup_no_update",
        """
        CREATE TRIGGER live_owner_pickup_no_update
        BEFORE UPDATE ON live_owner_pickup
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_owner_pickup_no_delete",
        """
        CREATE TRIGGER live_owner_pickup_no_delete
        BEFORE DELETE ON live_owner_pickup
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


def _kind(value: object) -> str | None:
    if type(value) is str:
        return value
    return None


def _bit(value: object) -> int | None:
    if value is True:
        return 1
    if value is False:
        return 0
    return None


def _fetch(
    conn: sqlite3.Connection, object_kind: str, walls_locked: int
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (object_kind, walls_locked)).fetchone()


def _same(
    row: tuple[object, ...],
    object_kind: str,
    walls_locked: int,
    recovered: int,
    used_return_key: int,
) -> bool:
    return (
        row[0] == object_kind
        and row[1] == walls_locked
        and row[2] == recovered
        and row[3] == used_return_key
    )


def store_owner_pickup(
    conn: sqlite3.Connection,
    *,
    actor_owns: bool,
    object_kind: str,
    walls_locked: bool,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one owner pickup. The same kind and lock do not write again."""
    accepted = check_owner_pickup(
        actor_owns=actor_owns,
        object_kind=object_kind,
        walls_locked=walls_locked,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    kind = _kind(object_kind)
    locked = _bit(walls_locked)
    if kind is None or locked is None:
        return accepted
    recovered = accepted["recovered"]
    used_return_key = accepted["used_return_key"]
    if recovered is not True or used_return_key is not False:
        raise ParcelObjectError("history_rewrite")
    stored = _fetch(conn, kind, locked)
    if stored is not None:
        if _same(stored, kind, locked, 1, 0):
            return accepted
        raise ParcelObjectError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (kind, locked, 1, 0))
    return accepted
