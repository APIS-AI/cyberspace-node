"""Store one live object node after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An object node is written only after check_object_node accepts it.
This module does not copy those rules.
The row records whether the node supports objects, whether a vault is ready,
and that the node is valid.
Object support without a vault writes nothing.
The same support and vault facts do not write again.
A different validity fact is history_rewrite and leaves the row.
A flag that is not a bool is not stored.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_objects import ParcelObjectError, check_object_node

_TABLE = "live_object_node"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_object_node (
    supports_objects INTEGER NOT NULL,
    vault_ready INTEGER NOT NULL,
    valid INTEGER NOT NULL,
    PRIMARY KEY (supports_objects, vault_ready)
)
"""

_INSERT = """
INSERT INTO live_object_node (
    supports_objects, vault_ready, valid
) VALUES (?, ?, ?)
"""

_READ = """
SELECT supports_objects, vault_ready, valid
FROM live_object_node
WHERE supports_objects = ? AND vault_ready = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_object_node table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_object_node_no_update",
        """
        CREATE TRIGGER live_object_node_no_update
        BEFORE UPDATE ON live_object_node
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_object_node_no_delete",
        """
        CREATE TRIGGER live_object_node_no_delete
        BEFORE DELETE ON live_object_node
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


def _bit(value: object) -> int | None:
    if value is True:
        return 1
    if value is False:
        return 0
    return None


def _fetch(
    conn: sqlite3.Connection, supports_objects: int, vault_ready: int
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (supports_objects, vault_ready)).fetchone()


def _same(
    row: tuple[object, ...],
    supports_objects: int,
    vault_ready: int,
    valid: int,
) -> bool:
    return (
        row[0] == supports_objects
        and row[1] == vault_ready
        and row[2] == valid
    )


def store_object_node(
    conn: sqlite3.Connection,
    *,
    supports_objects: bool,
    vault_ready: bool,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one object node. The same support and vault facts do not write again."""
    accepted = check_object_node(
        supports_objects=supports_objects,
        vault_ready=vault_ready,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    supports = _bit(supports_objects)
    ready = _bit(vault_ready)
    if supports is None or ready is None:
        return accepted
    valid = accepted["valid"]
    if valid is not True:
        raise ParcelObjectError("history_rewrite")
    stored = _fetch(conn, supports, ready)
    if stored is not None:
        if _same(stored, supports, ready, 1):
            return accepted
        raise ParcelObjectError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (supports, ready, 1))
    return accepted
