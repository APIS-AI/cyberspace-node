"""Store one live stream sight after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A sight is written only after check_stream_sight accepts it.
This module does not copy those rules.
The check returns kind stream_sight, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream delivery row.
The table is live_stream_sight.
This is not live_stream_delivery.
This store does not call that store.
This store does not call the write store.
The delivery row is not replaced.
Sight can cross an open room line.
A body in the next room is in the stream when it falls inside the sight
volume and no blocking wall cuts the view.
The record keeps that body's room.
Looking does not join and does not grant that room.
The check does not store the sight.
This store does not look.
node_id, viewer_id, and body_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
viewer_room_id and body_room_id stay on the row and are the key.
Each may be null.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A room id whose type is not str, and is not null, is history_rewrite.
A string subclass of that room id is history_rewrite.
Null compares with IS.
The same pair of rooms does not write again.
A named room on either side is another row.
sight_meters stays on the row and is the key.
It is stored so an int and the same float are different rows.
An int and a float are packed the way a scaffold shell bound is packed.
This store does not call that store.
A missing sight_meters is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative sight_meters is history_rewrite.
Zero is a row.
blocking stays on the row and is the key.
It may be true or false.
A missing blocking is history_rewrite.
A blocking whose type is not bool is history_rewrite.
True and false are different rows.
in_stream stays on the row and is the key.
It may be true or false.
A missing in_stream is history_rewrite.
An in_stream whose type is not bool is history_rewrite.
True and false are different rows.
Positions and the line stay off the row, so both outcomes can be recorded
for the same viewer, body, rooms, meters, and blocking.
A different in_stream is another row.
grants_room stays on the row as false and is not the key.
A missing grants_room still records as false.
True grants_room, or a grants_room that is not a bool, is history_rewrite.
A different grants_room for the same eight is history_rewrite.
viewer_x, viewer_y, viewer_z, body_x, body_y, body_z, and line_open stay
off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Uniqueness is node_id, viewer_id, body_id, viewer_room_id, body_room_id,
sight_meters, blocking, and in_stream.
The same eight do not write again.
A missing kind still records as stream_sight.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false
on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not look.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_stream_sight import ObservationError, check_stream_sight

_TABLE = "live_stream_sight"
_KIND = "stream_sight"
_OFF_CARD = (
    "viewer_x",
    "viewer_y",
    "viewer_z",
    "body_x",
    "body_y",
    "body_z",
    "line_open",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_stream_sight (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    body_id TEXT NOT NULL,
    viewer_room_id TEXT,
    body_room_id TEXT,
    sight_meters BLOB NOT NULL,
    blocking INTEGER NOT NULL,
    in_stream INTEGER NOT NULL,
    grants_room INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_sight (
    kind,
    node_id,
    viewer_id,
    body_id,
    viewer_room_id,
    body_room_id,
    sight_meters,
    blocking,
    in_stream,
    grants_room,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    body_id,
    viewer_room_id,
    body_room_id,
    sight_meters,
    blocking,
    in_stream,
    grants_room,
    accepted,
    readable
FROM live_stream_sight
WHERE node_id = ?
  AND viewer_id = ?
  AND body_id = ?
  AND viewer_room_id IS ?
  AND body_room_id IS ?
  AND sight_meters IS ?
  AND blocking = ?
  AND in_stream = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_sight table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_sight_no_update",
        """
        CREATE TRIGGER live_stream_sight_no_update
        BEFORE UPDATE ON live_stream_sight
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_sight_no_delete",
        """
        CREATE TRIGGER live_stream_sight_no_delete
        BEFORE DELETE ON live_stream_sight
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _OFF:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _off_card(accepted: dict[str, object]) -> None:
    for name in _OFF_CARD:
        if name in accepted and accepted[name] is not None:
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _choice(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _room(accepted: dict[str, object], field: str) -> str | None:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _span(value: object) -> bytes:
    if type(value) is int:
        if value < 0:
            raise ObservationError("history_rewrite")
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value) and value >= 0:
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _sight_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    body_id = _plain(accepted, "body_id")
    _off_card(accepted)
    viewer_room_id = _room(accepted, "viewer_room_id")
    body_room_id = _room(accepted, "body_room_id")
    if "sight_meters" not in accepted:
        raise ObservationError("history_rewrite")
    packed = _span(accepted["sight_meters"])
    return (
        kind,
        node_id,
        viewer_id,
        body_id,
        viewer_room_id,
        body_room_id,
        packed,
        _choice(accepted, "blocking"),
        _choice(accepted, "in_stream"),
        _false_bit(accepted, "grants_room"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:9]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_sight(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    body_id: object,
    viewer_room_id: object,
    body_room_id: object,
    viewer_x: object,
    viewer_y: object,
    viewer_z: object,
    body_x: object,
    body_y: object,
    body_z: object,
    sight_meters: object,
    line_open: object,
    blocking: object,
    joins: object = False,
    grants_room: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted sight. The same eight do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_sight(
        node_id=node_id,
        viewer_id=viewer_id,
        body_id=body_id,
        viewer_room_id=viewer_room_id,
        body_room_id=body_room_id,
        viewer_x=viewer_x,
        viewer_y=viewer_y,
        viewer_z=viewer_z,
        body_x=body_x,
        body_y=body_y,
        body_z=body_z,
        sight_meters=sight_meters,
        line_open=line_open,
        blocking=blocking,
        joins=joins,
        grants_room=grants_room,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _sight_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
