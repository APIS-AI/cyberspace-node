"""Store one live wall segment after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A wall segment is written only after check_wall_segment accepts it.
This module does not copy those rules.
The row records the wall, the parcel, the cell face, and the flags.
A phantom segment has no collision. A sealed segment blocks traversal.
The segment stays a logical wall. It is not a visible object.
One attachment point is a count. The point payload is not stored.
An attached object id is stored. Transparency stays implicit and is not a column.
The same wall does not write again.
A different face, flag, count, or attached object is history_rewrite
and leaves the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import sqlite3

from sprawl_wall_segment import WallSegmentError, check_wall_segment

_TABLE = "live_wall_segment"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_wall_segment (
    wall_id TEXT NOT NULL,
    parcel_id TEXT NOT NULL,
    cell_face TEXT NOT NULL,
    phantom INTEGER NOT NULL,
    visible INTEGER NOT NULL,
    sealed INTEGER NOT NULL,
    collision INTEGER NOT NULL,
    traversal_blocked INTEGER NOT NULL,
    logical_wall INTEGER NOT NULL,
    visible_object INTEGER NOT NULL,
    attachment_count INTEGER NOT NULL,
    point_present INTEGER NOT NULL,
    attached_object_id TEXT NOT NULL,
    PRIMARY KEY (wall_id)
)
"""

_INSERT = """
INSERT INTO live_wall_segment (
    wall_id, parcel_id, cell_face, phantom, visible, sealed, collision,
    traversal_blocked, logical_wall, visible_object, attachment_count,
    point_present, attached_object_id
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT wall_id, parcel_id, cell_face, phantom, visible, sealed, collision,
       traversal_blocked, logical_wall, visible_object, attachment_count,
       point_present, attached_object_id
FROM live_wall_segment
WHERE wall_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_wall_segment table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_wall_segment_no_update",
        """
        CREATE TRIGGER live_wall_segment_no_update
        BEFORE UPDATE ON live_wall_segment
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_wall_segment_no_delete",
        """
        CREATE TRIGGER live_wall_segment_no_delete
        BEFORE DELETE ON live_wall_segment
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


def _attached(value: object) -> str:
    if value is None:
        return ""
    if type(value) is str:
        return value
    return repr(value)


def _fetch(conn: sqlite3.Connection, wall_id: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (wall_id,)).fetchone()


def _same(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    point = accepted["attachment_point"]
    return (
        row[0] == accepted["wall_id"]
        and row[1] == accepted["parcel_id"]
        and row[2] == accepted["cell_face"]
        and row[3] == _bit(accepted["phantom"])
        and row[4] == _bit(accepted["visible"])
        and row[5] == _bit(accepted["sealed"])
        and row[6] == _bit(accepted["collision"])
        and row[7] == _bit(accepted["traversal_blocked"])
        and row[8] == _bit(accepted["logical_wall"])
        and row[9] == _bit(accepted["visible_object"])
        and row[10] == accepted["attachment_count"]
        and row[11] == (0 if point is None else 1)
        and row[12] == _attached(accepted["attached_object_id"])
    )


def store_wall_segment(
    conn: sqlite3.Connection,
    *,
    wall_id: str,
    parcel_id: str,
    cell_face: str,
    phantom: bool = False,
    visible: bool = False,
    sealed: bool = False,
    attachment_points: list[object] | None = None,
    attached_object_id: str | None = None,
    transparency: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one wall segment. The same wall does not write again."""
    accepted = check_wall_segment(
        wall_id=wall_id,
        parcel_id=parcel_id,
        cell_face=cell_face,
        phantom=phantom,
        visible=visible,
        sealed=sealed,
        attachment_points=attachment_points,
        attached_object_id=attached_object_id,
        transparency=transparency,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    wall = accepted["wall_id"]
    if type(wall) is not str:
        raise WallSegmentError("id_missing")
    stored = _fetch(conn, wall)
    if stored is not None:
        if _same(stored, accepted):
            return accepted
        raise WallSegmentError("history_rewrite")
    point = accepted["attachment_point"]
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            wall,
            accepted["parcel_id"],
            accepted["cell_face"],
            _bit(accepted["phantom"]),
            _bit(accepted["visible"]),
            _bit(accepted["sealed"]),
            _bit(accepted["collision"]),
            _bit(accepted["traversal_blocked"]),
            _bit(accepted["logical_wall"]),
            _bit(accepted["visible_object"]),
            accepted["attachment_count"],
            0 if point is None else 1,
            _attached(accepted["attached_object_id"]),
        ),
    )
    return accepted
