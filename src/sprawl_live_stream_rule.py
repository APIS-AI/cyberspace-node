"""Store one live stream rule after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A rule is written only after check_stream_rule accepts it.
This module does not copy those rules.
The check returns kind stream_rule, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the object stream body row.
The table is live_stream_rule.
This is not live_object_stream_body.
This store does not call that store.
This store does not call the smelt store.
The body row is not replaced.
The hook runs before the tick.
A granted plugin names how far the room can be seen, how far speech carries,
gravity, speed, and which objects block sight.
Physics is once per room, so every connection shares this rule.
Looking does not join.
The check does not write a position.
This store does not write a position.
node_id stays on the row and is the key.
A missing node_id is history_rewrite.
An empty node_id is history_rewrite.
A string subclass of that node_id is history_rewrite.
room_id stays on the row and is the key.
It may be null.
A missing room_id is history_rewrite.
An empty room_id is history_rewrite.
A room id whose type is not str, and is not null, is history_rewrite.
A string subclass of that room id is history_rewrite.
Null compares with IS.
The same null room does not write again.
A named room is another row.
sight_meters, hearing_meters, gravity, and speed_meters stay on the row and
are the key.
Each one is stored so an int and the same float are different rows.
An int and a float are packed the way a scaffold shell bound is packed.
This store does not call that store.
A missing one of those is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
blocking stays on the row and is the key.
The check returns a tuple of plain ids, in the order given.
That tuple is stored as newline-separated text, with no trailing newline.
An empty tuple is empty text.
A missing blocking is history_rewrite.
A blocking whose type is not tuple is history_rewrite.
A tuple subclass is history_rewrite.
An empty id inside is history_rewrite.
A string subclass of an id is history_rewrite.
A repeated id is history_rewrite.
A different order is another row.
The same text does not write again.
shared stays on the row as true and is not the key.
A missing shared still records as true.
False shared, or a shared that is not a bool, is history_rewrite.
writes_position stays on the row as false and is not the key.
A missing writes_position still records as false.
A true writes_position is history_rewrite.
A writes_position whose type is not bool is history_rewrite.
A different shared or writes_position for the same seven is history_rewrite.
granted, before_tick, and per_connection stay off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
pixels, skeleton, and camera stay off the row.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Uniqueness is node_id, room_id, sight_meters, hearing_meters, gravity,
speed_meters, and blocking.
The same seven do not write again.
A missing kind still records as stream_rule.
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
It does not write a position.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_stream_rule import ObservationError, check_stream_rule

_TABLE = "live_stream_rule"
_KIND = "stream_rule"
_MEASURES = (
    "sight_meters",
    "hearing_meters",
    "gravity",
    "speed_meters",
)
_OFF_CARD = (
    "granted",
    "before_tick",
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
CREATE TABLE IF NOT EXISTS live_stream_rule (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    room_id TEXT,
    sight_meters BLOB NOT NULL,
    hearing_meters BLOB NOT NULL,
    gravity BLOB NOT NULL,
    speed_meters BLOB NOT NULL,
    blocking TEXT NOT NULL,
    shared INTEGER NOT NULL,
    writes_position INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_rule (
    kind,
    node_id,
    room_id,
    sight_meters,
    hearing_meters,
    gravity,
    speed_meters,
    blocking,
    shared,
    writes_position,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    room_id,
    sight_meters,
    hearing_meters,
    gravity,
    speed_meters,
    blocking,
    shared,
    writes_position,
    accepted,
    readable
FROM live_stream_rule
WHERE node_id = ?
  AND room_id IS ?
  AND sight_meters IS ?
  AND hearing_meters IS ?
  AND gravity IS ?
  AND speed_meters IS ?
  AND blocking = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_rule table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_rule_no_update",
        """
        CREATE TRIGGER live_stream_rule_no_update
        BEFORE UPDATE ON live_stream_rule
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_rule_no_delete",
        """
        CREATE TRIGGER live_stream_rule_no_delete
        BEFORE DELETE ON live_stream_rule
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


def _walls(accepted: dict[str, object]) -> str:
    if "blocking" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["blocking"]
    if type(value) is not tuple:
        raise ObservationError("history_rewrite")
    seen: set[str] = set()
    rows: list[str] = []
    for item in value:
        if type(item) is not str or item == "":
            raise ObservationError("history_rewrite")
        if item in seen:
            raise ObservationError("history_rewrite")
        seen.add(item)
        rows.append(item)
    return "\n".join(rows)


def _rule_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    _off_card(accepted)
    room_id = _room(accepted)
    packed = _measures(accepted)
    blocking = _walls(accepted)
    return (
        kind,
        node_id,
        room_id,
        *packed,
        blocking,
        _bit(accepted, "shared"),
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
    return conn.execute(_READ, key[1:8]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_rule(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    room_id: object,
    sight_meters: object,
    hearing_meters: object,
    gravity: object,
    speed_meters: object,
    granted: object,
    before_tick: object,
    blocking: object = (),
    shared: object = True,
    per_connection: object = False,
    joins: object = False,
    writes_position: object = False,
    pixels: object = False,
    skeleton: object = False,
    camera: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted rule. The same seven do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_rule(
        node_id=node_id,
        room_id=room_id,
        sight_meters=sight_meters,
        hearing_meters=hearing_meters,
        gravity=gravity,
        speed_meters=speed_meters,
        granted=granted,
        before_tick=before_tick,
        blocking=blocking,
        shared=shared,
        per_connection=per_connection,
        joins=joins,
        writes_position=writes_position,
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
    key = _rule_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
