"""Store one live foreign return after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A foreign return is written only after check_foreign_return accepts it.
This module does not copy those rules.
The row records the return key, that the object was returned, and that
the key was used.
Group owner, group admin, room.edit, and the node owner stay off the row.
A return without the parcel return key writes nothing.
The same key does not write again.
A different returned fact is history_rewrite and leaves the row.
A key that is not a str is not stored.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_objects import ParcelObjectError, check_foreign_return

_TABLE = "live_foreign_return"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_foreign_return (
    return_key TEXT NOT NULL,
    returned INTEGER NOT NULL,
    used_return_key INTEGER NOT NULL,
    PRIMARY KEY (return_key)
)
"""

_INSERT = """
INSERT INTO live_foreign_return (
    return_key, returned, used_return_key
) VALUES (?, ?, ?)
"""

_READ = """
SELECT return_key, returned, used_return_key
FROM live_foreign_return
WHERE return_key = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_foreign_return table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_foreign_return_no_update",
        """
        CREATE TRIGGER live_foreign_return_no_update
        BEFORE UPDATE ON live_foreign_return
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_foreign_return_no_delete",
        """
        CREATE TRIGGER live_foreign_return_no_delete
        BEFORE DELETE ON live_foreign_return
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


def _key(value: object) -> str | None:
    if type(value) is str:
        return value
    return None


def _fetch(conn: sqlite3.Connection, return_key: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (return_key,)).fetchone()


def _same(
    row: tuple[object, ...],
    return_key: str,
    returned: int,
    used_return_key: int,
) -> bool:
    return row[0] == return_key and row[1] == returned and row[2] == used_return_key


def store_foreign_return(
    conn: sqlite3.Connection,
    *,
    has_return_key: bool,
    actor_is_group_owner: bool = False,
    has_room_edit: bool = False,
    actor_is_node_owner: bool = False,
    has_group_admin: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one foreign return. The same key does not write again."""
    accepted = check_foreign_return(
        has_return_key=has_return_key,
        actor_is_group_owner=actor_is_group_owner,
        has_room_edit=has_room_edit,
        actor_is_node_owner=actor_is_node_owner,
        has_group_admin=has_group_admin,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    key = _key(accepted["return_key"])
    if key is None:
        return accepted
    returned = accepted["returned"]
    used_return_key = accepted["used_return_key"]
    if returned is not True or used_return_key is not True:
        raise ParcelObjectError("history_rewrite")
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key, 1, 1):
            return accepted
        raise ParcelObjectError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (key, 1, 1))
    return accepted
