"""Store one live room membership after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A room membership is written only after check_room_membership accepts it.
This module does not copy those rules.
The row records the room id, whether the point fell home, whether it is
outside a room, and that it was not ejected.
A shared face belongs to the room whose minimum includes it.
Open space inside the node is outside a room and is not an ejection.
Outside the node falls home.
A point in more than one room is refused by the check.
The same room, home fact, and outside fact do not write again.
A different ejected fact is history_rewrite and leaves the row.
A room id that is not a str and is not None is not stored.
An omitted room id is stored as JSON null.
A home flag that is not a bool is not stored.
An outside flag that is not a bool is not stored.
An ejected flag that is not a bool is not stored.
The point and the cuboids stay off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not move an owner.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_room_membership import RoomMembershipError, check_room_membership

_TABLE = "live_room_membership"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_room_membership (
    room_id TEXT NOT NULL,
    home_fallback INTEGER NOT NULL,
    outside_room INTEGER NOT NULL,
    ejected INTEGER NOT NULL,
    PRIMARY KEY (room_id, home_fallback, outside_room)
)
"""

_INSERT = """
INSERT INTO live_room_membership (
    room_id, home_fallback, outside_room, ejected
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT room_id, home_fallback, outside_room, ejected
FROM live_room_membership
WHERE room_id = ? AND home_fallback = ? AND outside_room = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_room_membership table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_room_membership_no_update",
        """
        CREATE TRIGGER live_room_membership_no_update
        BEFORE UPDATE ON live_room_membership
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_room_membership_no_delete",
        """
        CREATE TRIGGER live_room_membership_no_delete
        BEFORE DELETE ON live_room_membership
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


def _room_text(value: object) -> str | None:
    if value is None or type(value) is str:
        return json.dumps(value)
    return None


def _flag(value: object) -> int | None:
    if type(value) is not bool:
        return None
    return 1 if value else 0


def _fetch(
    conn: sqlite3.Connection, room_id: str, home_fallback: int, outside_room: int
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (room_id, home_fallback, outside_room)).fetchone()


def _same(
    row: tuple[object, ...],
    room_id: str,
    home_fallback: int,
    outside_room: int,
    ejected: int,
) -> bool:
    return (
        row[0] == room_id
        and row[1] == home_fallback
        and row[2] == outside_room
        and row[3] == ejected
    )


def store_room_membership(
    conn: sqlite3.Connection,
    *,
    point: object,
    rooms: object,
    node_min: object,
    node_max: object,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one membership. The same room and flags do not write again."""
    accepted = check_room_membership(
        point=point,
        rooms=rooms,
        node_min=node_min,
        node_max=node_max,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    room_id = _room_text(accepted["room_id"])
    home_fallback = _flag(accepted["home_fallback"])
    outside_room = _flag(accepted["outside_room"])
    ejected = _flag(accepted["ejected"])
    if (
        room_id is None
        or home_fallback is None
        or outside_room is None
        or ejected is None
    ):
        return accepted
    if ejected != 0:
        raise RoomMembershipError("history_rewrite")
    if accepted["stored"] is not False or accepted["owner_moved"] is not False:
        raise RoomMembershipError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise RoomMembershipError("history_rewrite")
    stored = _fetch(conn, room_id, home_fallback, outside_room)
    if stored is not None:
        if _same(stored, room_id, home_fallback, outside_room, ejected):
            return accepted
        raise RoomMembershipError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (room_id, home_fallback, outside_room, ejected))
    return accepted
