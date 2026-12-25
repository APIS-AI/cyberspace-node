"""Store one live stream fan-out after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A fan-out is written only after check_stream_fanout accepts it.
This module does not copy those rules.
The check returns kind stream_fanout, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream neighbor row.
The table is live_stream_fanout.
This is not live_stream_neighbor.
This store does not call that store.
This store does not call the view store.
The neighbor row is not replaced.
The node simulates once.
Every connection that can see a body gets that position, that room, and that
movement rule.
A different copy is refused.
A connection that cannot see is not on the copy.
The check does not send.
This store does not send and it does not join.
node_id and body_id stay on the row and are the key.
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
movement_rule stays on the row and is the key.
A missing movement_rule is history_rewrite.
An empty movement_rule is history_rewrite.
A movement_rule whose type is not str is history_rewrite.
A string subclass of that movement_rule is history_rewrite.
position_x, position_y, and position_z stay on the row and are the key.
Each one is stored so an int and the same float are different rows.
Pack an int and a float the way sprawl_live_scaffold_shell.py packs a bound.
This store does not call that store.
A missing one of those is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative position is a row.
Zero is a row.
connection_ids stays on the row and is the key.
The check returns a tuple of plain connection ids, in order, not the copy
coordinates.
Store that tuple as one text.
Each id is its decimal character length, a colon, and the id.
Join those pieces with a comma.
An empty tuple is an empty text.
Read a piece by that length, so a comma inside an id stays in the id.
A missing connection_ids is history_rewrite.
A value whose type is not tuple is history_rewrite.
A list is history_rewrite.
An id whose type is not str is history_rewrite.
A string subclass of an id is history_rewrite.
An empty id is history_rewrite.
A repeated id is history_rewrite.
Order is part of the text.
A different order is another row.
blind stays on the row and is the key.
Store it with that same text.
A missing blind is history_rewrite.
A value whose type is not tuple is history_rewrite.
A repeated id in blind is history_rewrite.
An id that is also in connection_ids is history_rewrite.
An id in blind whose type is not str is history_rewrite.
A string subclass of an id in blind is history_rewrite.
An empty id in blind is history_rewrite.
once stays on the row as true and is not the key.
A missing once still records as true.
False once, or an once that is not a bool, is history_rewrite.
sends stays on the row as false and is not the key.
A missing sends still records as false.
True sends, or a sends that is not a bool, is history_rewrite.
A different once or sends for the same nine is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
copies stays off the row.
The check does not return it.
A planted copies value is history_rewrite.
A null copies still records the row and stays off it.
Uniqueness is node_id, body_id, room_id, movement_rule, position_x,
position_y, position_z, connection_ids, and blind.
The same nine do not write again.
A copy that does not match the position, the room, or the rule is refused.
A duplicate connection is refused.
A blind id that can see is refused.
once that is not true is refused.
A missing kind still records as stream_fanout.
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
It does not send.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_stream_fanout import ObservationError, check_stream_fanout

_TABLE = "live_stream_fanout"
_KIND = "stream_fanout"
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
CREATE TABLE IF NOT EXISTS live_stream_fanout (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    body_id TEXT NOT NULL,
    room_id TEXT,
    movement_rule TEXT NOT NULL,
    position_x BLOB NOT NULL,
    position_y BLOB NOT NULL,
    position_z BLOB NOT NULL,
    connection_ids TEXT NOT NULL,
    blind TEXT NOT NULL,
    once INTEGER NOT NULL,
    sends INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_fanout (
    kind,
    node_id,
    body_id,
    room_id,
    movement_rule,
    position_x,
    position_y,
    position_z,
    connection_ids,
    blind,
    once,
    sends,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    body_id,
    room_id,
    movement_rule,
    position_x,
    position_y,
    position_z,
    connection_ids,
    blind,
    once,
    sends,
    accepted,
    readable
FROM live_stream_fanout
WHERE node_id = ?
  AND body_id = ?
  AND room_id IS ?
  AND movement_rule = ?
  AND position_x = ?
  AND position_y = ?
  AND position_z = ?
  AND connection_ids = ?
  AND blind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_fanout table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_fanout_no_update",
        """
        CREATE TRIGGER live_stream_fanout_no_update
        BEFORE UPDATE ON live_stream_fanout
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_fanout_no_delete",
        """
        CREATE TRIGGER live_stream_fanout_no_delete
        BEFORE DELETE ON live_stream_fanout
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


def _position(accepted: dict[str, object], field: str) -> bytes:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    return _pack(accepted[field])


def _id_text(value: object) -> tuple[str, set[str]]:
    if type(value) is not tuple:
        raise ObservationError("history_rewrite")
    parts: list[str] = []
    named: set[str] = set()
    for item in value:
        if type(item) is not str or item == "":
            raise ObservationError("history_rewrite")
        if item in named:
            raise ObservationError("history_rewrite")
        named.add(item)
        parts.append(f"{len(item)}:{item}")
    return ",".join(parts), named


def _blind_text(value: object, seen: set[str]) -> str:
    if type(value) is not tuple:
        raise ObservationError("history_rewrite")
    parts: list[str] = []
    named: set[str] = set()
    for item in value:
        if type(item) is not str or item == "":
            raise ObservationError("history_rewrite")
        if item in named or item in seen:
            raise ObservationError("history_rewrite")
        named.add(item)
        parts.append(f"{len(item)}:{item}")
    return ",".join(parts)


def _copies_off(accepted: dict[str, object]) -> None:
    if "copies" not in accepted:
        return
    if accepted["copies"] is not None:
        raise ObservationError("history_rewrite")


def _fanout_key(accepted: dict[str, object]) -> tuple[object, ...]:
    _copies_off(accepted)
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    body_id = _plain(accepted, "body_id")
    room_id = _room(accepted)
    rule = _plain(accepted, "movement_rule")
    if "connection_ids" not in accepted:
        raise ObservationError("history_rewrite")
    connection_ids, seen = _id_text(accepted["connection_ids"])
    if "blind" not in accepted:
        raise ObservationError("history_rewrite")
    blind = _blind_text(accepted["blind"], seen)
    return (
        kind,
        node_id,
        body_id,
        room_id,
        rule,
        _position(accepted, "position_x"),
        _position(accepted, "position_y"),
        _position(accepted, "position_z"),
        connection_ids,
        blind,
        _bit(accepted, "once"),
        _false_bit(accepted, "sends"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:10]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_fanout(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    body_id: object,
    room_id: object,
    movement_rule: object,
    position_x: object,
    position_y: object,
    position_z: object,
    copies: object = (),
    blind: object = (),
    once: object = True,
    sends: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted fan-out. The same nine do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_fanout(
        node_id=node_id,
        body_id=body_id,
        room_id=room_id,
        movement_rule=movement_rule,
        position_x=position_x,
        position_y=position_y,
        position_z=position_z,
        copies=copies,
        blind=blind,
        once=once,
        sends=sends,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _fanout_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
