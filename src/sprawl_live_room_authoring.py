"""Store one live room authoring after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A room authoring is written only after check_room_authoring accepts it.
This module does not copy those rules.
The row records that nothing was stored and that the owner was not moved.
A shared face is valid.
A crossing interior is refused by the check.
The same observation does not write again.
A different stored or owner_moved fact is history_rewrite and leaves the row.
A stored flag that is not a bool is not stored.
An owner_moved flag that is not a bool is not stored.
The room geometry stays off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not move an owner.
"""

from __future__ import annotations

import sqlite3

from sprawl_room_membership import RoomMembershipError, check_room_authoring

_TABLE = "live_room_authoring"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_room_authoring (
    stored INTEGER NOT NULL,
    owner_moved INTEGER NOT NULL,
    PRIMARY KEY (stored, owner_moved)
)
"""

_INSERT = """
INSERT INTO live_room_authoring (
    stored, owner_moved
) VALUES (?, ?)
"""

_READ = """
SELECT stored, owner_moved
FROM live_room_authoring
ORDER BY stored, owner_moved
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_room_authoring table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_room_authoring_no_update",
        """
        CREATE TRIGGER live_room_authoring_no_update
        BEFORE UPDATE ON live_room_authoring
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_room_authoring_no_delete",
        """
        CREATE TRIGGER live_room_authoring_no_delete
        BEFORE DELETE ON live_room_authoring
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


def _fetch(conn: sqlite3.Connection) -> list[tuple[object, ...]] | None:
    if not _table_exists(conn):
        return None
    return list(conn.execute(_READ))


def _quiet_row(row: tuple[object, ...]) -> bool:
    return row[0] == 0 and row[1] == 0


def store_room_authoring(
    conn: sqlite3.Connection,
    *,
    rooms: object,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one authoring. The same observation does not write again."""
    accepted = check_room_authoring(
        rooms=rooms,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    stored = accepted["stored"]
    owner_moved = accepted["owner_moved"]
    if type(stored) is not bool or type(owner_moved) is not bool:
        return accepted
    if stored is not False or owner_moved is not False:
        raise RoomMembershipError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise RoomMembershipError("history_rewrite")
    existing = _fetch(conn)
    if existing:
        if all(_quiet_row(row) for row in existing):
            return accepted
        raise RoomMembershipError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (0, 0))
    return accepted
