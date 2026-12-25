"""Store one live reshape after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A reshape is written only after check_reshape accepts it.
This module does not copy those rules.
The row records the teleport point and that the new occupied cells
still contain it.
The occupied cells are not stored.
The same point does not write again.
A different containment fact for that point is history_rewrite
and leaves the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping

from sprawl_parcel_entry import ParcelEntryError, check_reshape

_TABLE = "live_reshape"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_reshape (
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    z INTEGER NOT NULL,
    contained INTEGER NOT NULL,
    listed_by_node INTEGER NOT NULL,
    PRIMARY KEY (x, y, z)
)
"""

_INSERT = """
INSERT INTO live_reshape (
    x, y, z, contained, listed_by_node
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT x, y, z, contained, listed_by_node
FROM live_reshape
WHERE x = ? AND y = ? AND z = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_reshape table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_reshape_no_update",
        """
        CREATE TRIGGER live_reshape_no_update
        BEFORE UPDATE ON live_reshape
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_reshape_no_delete",
        """
        CREATE TRIGGER live_reshape_no_delete
        BEFORE DELETE ON live_reshape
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


def _bit(value: object) -> int:
    if value is True:
        return 1
    return 0


def _axes(point: object) -> tuple[object, object, object]:
    if isinstance(point, Mapping):
        return (point["x"], point["y"], point["z"])
    if type(point) in (tuple, list) and len(point) == 3:
        return (point[0], point[1], point[2])
    raise ParcelEntryError("teleport_outside")


def _fetch(
    conn: sqlite3.Connection,
    x: object,
    y: object,
    z: object,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (x, y, z)).fetchone()


def _same(
    row: tuple[object, ...],
    x: object,
    y: object,
    z: object,
    accepted: dict[str, object],
) -> bool:
    return (
        row[0] == x
        and row[1] == y
        and row[2] == z
        and row[3] == 1
        and row[4] == _bit(accepted["listed_by_node"])
    )


def store_reshape(
    conn: sqlite3.Connection,
    *,
    cells: object,
    teleport_point: object,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one kept teleport point. The same coordinates do not write again."""
    accepted = check_reshape(
        cells=cells,
        teleport_point=teleport_point,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    x, y, z = _axes(accepted["teleport_point"])
    stored = _fetch(conn, x, y, z)
    if stored is not None:
        if _same(stored, x, y, z, accepted):
            return accepted
        raise ParcelEntryError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            x,
            y,
            z,
            1,
            _bit(accepted["listed_by_node"]),
        ),
    )
    return accepted
