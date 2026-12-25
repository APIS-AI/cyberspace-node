"""Store one live stream reach after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A reach is written only after check_stream_reach accepts it.
This module does not copy those rules.
The check returns kind stream_reach, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream grant row.
The table is live_stream_reach.
This is not live_stream_grant.
This store does not call that store.
This store does not call the sight store.
The grant row is not replaced.
Visual range and hearing belong to one connection, at the place that person
stands.
Gravity and speed are the room's one physics result, so every connection
shares them.
A shared visual range is refused.
Physics for one connection is refused.
The check does not apply the range and it does not join.
This store does not apply the range.
node_id and connection_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
room_id stays on the row and is the key.
It may be null.
A missing room_id is history_rewrite.
An empty room_id is history_rewrite.
A room id whose type is not str, and is not null, is history_rewrite.
A string subclass of that room id is history_rewrite.
Null compares with IS.
The same null room does not write again.
A named room is another row.
stand_x, stand_y, and stand_z stay on the row and are the key.
Each one is stored so an int and the same float are different rows.
An int and a float are packed the way a scaffold shell bound is packed.
This store does not call that store.
A missing one of those is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative stand is a row.
visual_meters and hearing_meters stay on the row and are the key.
Each one is stored so an int and the same float are different rows.
They are packed the way a scaffold shell bound is packed.
A missing one of those is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative one of those is history_rewrite.
Zero is a row.
gravity stays on the row and is the key.
It is stored so an int and the same float are different rows.
It is packed the way a scaffold shell bound is packed.
A missing gravity is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative gravity is a row.
Zero is a row.
speed_meters stays on the row and is the key.
It is stored so an int and the same float are different rows.
It is packed the way a scaffold shell bound is packed.
A missing speed_meters is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative speed_meters is history_rewrite.
Zero is a row.
per_connection stays on the row as true and is not the key.
A missing per_connection still records as true.
False per_connection, or a per_connection that is not a bool, is
history_rewrite.
physics_shared stays on the row as true and is not the key.
A missing physics_shared still records as true.
False physics_shared, or a physics_shared that is not a bool, is
history_rewrite.
writes_position stays on the row as false and is not the key.
A missing writes_position still records as false.
True writes_position, or a writes_position that is not a bool, is
history_rewrite.
A different per_connection, physics_shared, or writes_position for the same
ten is history_rewrite.
shared_range and physics_per_connection stay off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Uniqueness is node_id, connection_id, room_id, stand_x, stand_y, stand_z,
visual_meters, hearing_meters, gravity, and speed_meters.
The same ten do not write again.
A missing kind still records as stream_reach.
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
It does not apply the range.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_stream_reach import ObservationError, check_stream_reach

_TABLE = "live_stream_reach"
_KIND = "stream_reach"
_OFF_CARD = (
    "shared_range",
    "physics_per_connection",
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
CREATE TABLE IF NOT EXISTS live_stream_reach (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    connection_id TEXT NOT NULL,
    room_id TEXT,
    stand_x BLOB NOT NULL,
    stand_y BLOB NOT NULL,
    stand_z BLOB NOT NULL,
    visual_meters BLOB NOT NULL,
    hearing_meters BLOB NOT NULL,
    gravity BLOB NOT NULL,
    speed_meters BLOB NOT NULL,
    per_connection INTEGER NOT NULL,
    physics_shared INTEGER NOT NULL,
    writes_position INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_reach (
    kind,
    node_id,
    connection_id,
    room_id,
    stand_x,
    stand_y,
    stand_z,
    visual_meters,
    hearing_meters,
    gravity,
    speed_meters,
    per_connection,
    physics_shared,
    writes_position,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    connection_id,
    room_id,
    stand_x,
    stand_y,
    stand_z,
    visual_meters,
    hearing_meters,
    gravity,
    speed_meters,
    per_connection,
    physics_shared,
    writes_position,
    accepted,
    readable
FROM live_stream_reach
WHERE node_id = ?
  AND connection_id = ?
  AND room_id IS ?
  AND stand_x IS ?
  AND stand_y IS ?
  AND stand_z IS ?
  AND visual_meters IS ?
  AND hearing_meters IS ?
  AND gravity IS ?
  AND speed_meters IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_reach table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_reach_no_update",
        """
        CREATE TRIGGER live_stream_reach_no_update
        BEFORE UPDATE ON live_stream_reach
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_reach_no_delete",
        """
        CREATE TRIGGER live_stream_reach_no_delete
        BEFORE DELETE ON live_stream_reach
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


def _true_bit(accepted: dict[str, object], field: str) -> int:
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


def _pack(value: object) -> bytes:
    if type(value) is int:
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value):
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _span(value: object) -> bytes:
    if type(value) is int:
        if value < 0:
            raise ObservationError("history_rewrite")
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value) and value >= 0:
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _signed(accepted: dict[str, object], field: str) -> bytes:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    return _pack(accepted[field])


def _meters(accepted: dict[str, object], field: str) -> bytes:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    return _span(accepted[field])


def _reach_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    connection_id = _plain(accepted, "connection_id")
    _off_card(accepted)
    room_id = _room(accepted, "room_id")
    return (
        kind,
        node_id,
        connection_id,
        room_id,
        _signed(accepted, "stand_x"),
        _signed(accepted, "stand_y"),
        _signed(accepted, "stand_z"),
        _meters(accepted, "visual_meters"),
        _meters(accepted, "hearing_meters"),
        _signed(accepted, "gravity"),
        _meters(accepted, "speed_meters"),
        _true_bit(accepted, "per_connection"),
        _true_bit(accepted, "physics_shared"),
        _false_bit(accepted, "writes_position"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:11]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_reach(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    connection_id: object,
    room_id: object,
    stand_x: object,
    stand_y: object,
    stand_z: object,
    visual_meters: object,
    hearing_meters: object,
    gravity: object,
    speed_meters: object,
    per_connection: object = True,
    physics_shared: object = True,
    shared_range: object = False,
    physics_per_connection: object = False,
    joins: object = False,
    writes_position: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reach. The same ten do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_reach(
        node_id=node_id,
        connection_id=connection_id,
        room_id=room_id,
        stand_x=stand_x,
        stand_y=stand_y,
        stand_z=stand_z,
        visual_meters=visual_meters,
        hearing_meters=hearing_meters,
        gravity=gravity,
        speed_meters=speed_meters,
        per_connection=per_connection,
        physics_shared=physics_shared,
        shared_range=shared_range,
        physics_per_connection=physics_per_connection,
        joins=joins,
        writes_position=writes_position,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _reach_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
