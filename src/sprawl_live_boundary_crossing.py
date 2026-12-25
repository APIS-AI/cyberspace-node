"""Store one live boundary crossing after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A boundary crossing is written only after check_boundary_crossing accepts it.
This module does not copy those rules.
The row records the boundary mode and that the crossing was traversable.
A passable side is one row.
A valid portal is another row.
Adjacency alone does not cross.
A solid side, a visible non-colliding side, and an invisible colliding side
stay closed.
A portal without a valid target stays closed.
Adjacency closes a portal even when the target is valid.
The same mode does not write again.
A different traversable fact is history_rewrite and leaves the row.
A boundary mode that is not a str is not stored.
A traversable flag that is not a bool is not stored.
A crossing that is not traversable is history_rewrite and writes nothing.
The portal target and the adjacency flag stay off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not move an owner.
"""

from __future__ import annotations

import sqlite3

from sprawl_room_membership import RoomMembershipError, check_boundary_crossing

_TABLE = "live_boundary_crossing"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_boundary_crossing (
    boundary_mode TEXT NOT NULL,
    traversable INTEGER NOT NULL,
    PRIMARY KEY (boundary_mode)
)
"""

_INSERT = """
INSERT INTO live_boundary_crossing (
    boundary_mode, traversable
) VALUES (?, ?)
"""

_READ = """
SELECT boundary_mode, traversable
FROM live_boundary_crossing
WHERE boundary_mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_boundary_crossing table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_boundary_crossing_no_update",
        """
        CREATE TRIGGER live_boundary_crossing_no_update
        BEFORE UPDATE ON live_boundary_crossing
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_boundary_crossing_no_delete",
        """
        CREATE TRIGGER live_boundary_crossing_no_delete
        BEFORE DELETE ON live_boundary_crossing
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


def _mode(value: object) -> str | None:
    if type(value) is str:
        return value
    return None


def _flag(value: object) -> int | None:
    if type(value) is not bool:
        return None
    return 1 if value else 0


def _fetch(conn: sqlite3.Connection, boundary_mode: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (boundary_mode,)).fetchone()


def _same(row: tuple[object, ...], boundary_mode: str, traversable: int) -> bool:
    return row[0] == boundary_mode and row[1] == traversable


def store_boundary_crossing(
    conn: sqlite3.Connection,
    *,
    boundary_mode: object,
    portal_valid: bool = False,
    adjacency_only: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one crossing. The same mode does not write again."""
    accepted = check_boundary_crossing(
        boundary_mode=boundary_mode,
        portal_valid=portal_valid,
        adjacency_only=adjacency_only,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    mode = _mode(boundary_mode)
    traversable = _flag(accepted["traversable"])
    if mode is None or traversable is None:
        return accepted
    if traversable != 1:
        raise RoomMembershipError("history_rewrite")
    if accepted["stored"] is not False or accepted["owner_moved"] is not False:
        raise RoomMembershipError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise RoomMembershipError("history_rewrite")
    stored = _fetch(conn, mode)
    if stored is not None:
        if _same(stored, mode, traversable):
            return accepted
        raise RoomMembershipError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (mode, traversable))
    return accepted
