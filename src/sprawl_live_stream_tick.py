"""Store one live stream tick after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A tick is written only after check_stream_tick accepts it.
This module does not copy those rules.
The check returns kind stream_tick, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream rule row.
The table is live_stream_tick.
This is not live_stream_rule.
This store does not call that store.
This store does not call the body store.
The rule row is not replaced.
The node simulates once for a room.
Every connection that can see a body gets that resolved position, that room,
and that movement rule.
A client may draw ahead between packets.
That guess is not the tick.
The check does not simulate.
This store does not simulate.
node_id, body_id, and movement_rule stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
position_x, position_y, and position_z stay on the row and are the key.
Each one is stored so an int and the same float are different rows.
An int and a float are packed the way a scaffold shell bound is packed.
This store does not call that store.
A missing one of those is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
room_id stays on the row and is the key.
It may be null.
A missing room_id is history_rewrite.
An empty room_id is history_rewrite.
A room id whose type is not str, and is not null, is history_rewrite.
A string subclass of that room id is history_rewrite.
Null compares with IS.
The same null room does not write again.
A named room is another row.
shared stays on the row as true and is not the key.
A missing shared still records as true.
False shared, or a shared that is not a bool, is history_rewrite.
once stays on the row as true and is not the key.
A missing once still records as true.
False once, or a once that is not a bool, is history_rewrite.
A different shared or once for the same seven is history_rewrite.
resolved stays off the row.
The check does not return it.
A planted resolved is history_rewrite.
A null resolved still records the row and stays off it.
drawn_ahead and per_connection stay off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
pixels, skeleton, and camera stay off the row.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Uniqueness is node_id, body_id, movement_rule, the three positions, and room_id.
The same seven do not write again.
A missing kind still records as stream_tick.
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
It does not simulate.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_stream_tick import ObservationError, check_stream_tick

_TABLE = "live_stream_tick"
_KIND = "stream_tick"
_MEASURES = (
    "position_x",
    "position_y",
    "position_z",
)
_OFF_CARD = (
    "resolved",
    "drawn_ahead",
    "per_connection",
    "pixels",
    "skeleton",
    "camera",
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
CREATE TABLE IF NOT EXISTS live_stream_tick (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    body_id TEXT NOT NULL,
    movement_rule TEXT NOT NULL,
    position_x BLOB NOT NULL,
    position_y BLOB NOT NULL,
    position_z BLOB NOT NULL,
    room_id TEXT,
    shared INTEGER NOT NULL,
    once INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_tick (
    kind,
    node_id,
    body_id,
    movement_rule,
    position_x,
    position_y,
    position_z,
    room_id,
    shared,
    once,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    body_id,
    movement_rule,
    position_x,
    position_y,
    position_z,
    room_id,
    shared,
    once,
    accepted,
    readable
FROM live_stream_tick
WHERE node_id = ?
  AND body_id = ?
  AND movement_rule = ?
  AND position_x IS ?
  AND position_y IS ?
  AND position_z IS ?
  AND room_id IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_tick table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_tick_no_update",
        """
        CREATE TRIGGER live_stream_tick_no_update
        BEFORE UPDATE ON live_stream_tick
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_tick_no_delete",
        """
        CREATE TRIGGER live_stream_tick_no_delete
        BEFORE DELETE ON live_stream_tick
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


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _room(accepted: dict[str, object]) -> str | None:
    if "room_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["room_id"]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _pack(value: object) -> bytes:
    if type(value) is int:
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value):
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _measures(accepted: dict[str, object]) -> tuple[bytes, ...]:
    packed: list[bytes] = []
    for name in _MEASURES:
        if name not in accepted:
            raise ObservationError("history_rewrite")
        packed.append(_pack(accepted[name]))
    return tuple(packed)


def _tick_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    body_id = _plain(accepted, "body_id")
    movement_rule = _plain(accepted, "movement_rule")
    _off_card(accepted)
    packed = _measures(accepted)
    room_id = _room(accepted)
    return (
        kind,
        node_id,
        body_id,
        movement_rule,
        *packed,
        room_id,
        _bit(accepted, "shared"),
        _bit(accepted, "once"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:8]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_tick(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    room_id: object,
    body_id: object,
    movement_rule: object,
    position_x: object,
    position_y: object,
    position_z: object,
    once: object,
    shared: object,
    resolved: object,
    drawn_ahead: object = False,
    per_connection: object = False,
    joins: object = False,
    pixels: object = False,
    skeleton: object = False,
    camera: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted tick. The same seven do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_tick(
        node_id=node_id,
        room_id=room_id,
        body_id=body_id,
        movement_rule=movement_rule,
        position_x=position_x,
        position_y=position_y,
        position_z=position_z,
        once=once,
        shared=shared,
        resolved=resolved,
        drawn_ahead=drawn_ahead,
        per_connection=per_connection,
        joins=joins,
        pixels=pixels,
        skeleton=skeleton,
        camera=camera,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _tick_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
