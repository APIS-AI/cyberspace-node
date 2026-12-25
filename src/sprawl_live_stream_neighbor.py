"""Store one live stream neighbor after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A neighbor is written only after check_stream_neighbor accepts it.
This module does not copy those rules.
The check returns kind stream_neighbor, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream view row.
The table is live_stream_neighbor.
This is not live_stream_view.
This store does not call that store.
This store does not call the wall store.
The view row is not replaced.
A spaceport next to a zero-gravity room keeps two gravities and two speeds.
The next step uses the rule of the room the body is in.
One gravity for both rooms is refused.
A closed line is refused.
Looking does not join and does not grant the other room.
The check does not simulate.
This store does not simulate, does not join, and does not grant the other room.
node_id, viewer_id, and body_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
viewer_room_id and body_room_id stay on the row and are the key.
Each is a plain string.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A room id whose type is not str is history_rewrite.
A string subclass of that room id is history_rewrite.
The two rooms differ.
A pair that names the same room is history_rewrite.
viewer_gravity and body_gravity stay on the row and are the key.
Each one is stored so an int and the same float are different rows.
Pack an int and a float the way sprawl_live_scaffold_shell.py packs a bound.
This store does not call that store.
A missing one of those is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative gravity is a row.
Zero is a row.
viewer_speed and body_speed stay on the row and are the key.
Each one is stored so an int and the same float are different rows.
Pack them the way a scaffold shell bound is packed.
A missing one of those is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative speed is history_rewrite.
Zero is a row.
viewer_rule and body_rule stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A rule whose type is not str is history_rewrite.
A string subclass of that rule is history_rewrite.
next_rule stays on the row and is not the key.
It equals body_rule.
A missing next_rule still records as that body_rule.
A next_rule whose type is not str is history_rewrite.
A string subclass of that next_rule is history_rewrite.
A next_rule that does not match body_rule is history_rewrite.
shared_gravity stays on the row as false and is not the key.
A missing shared_gravity still records as false.
True shared_gravity, or a shared_gravity that is not a bool, is history_rewrite.
simulates stays on the row as false and is not the key.
A missing simulates still records as false.
True simulates, or a simulates that is not a bool, is history_rewrite.
grants_room stays on the row as false and is not the key.
A missing grants_room still records as false.
True grants_room, or a grants_room that is not a bool, is history_rewrite.
A different next_rule, shared_gravity, simulates, or grants_room for the same
eleven is history_rewrite.
line_open stays off the row.
The check does not return it.
A planted line_open is history_rewrite.
A null line_open still records the row and stays off it.
Uniqueness is node_id, viewer_id, body_id, viewer_room_id, body_room_id,
viewer_gravity, body_gravity, viewer_speed, body_speed, viewer_rule, and
body_rule.
The same eleven do not write again.
A missing kind still records as stream_neighbor.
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

from sprawl_stream_neighbor import ObservationError, check_stream_neighbor

_TABLE = "live_stream_neighbor"
_KIND = "stream_neighbor"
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
CREATE TABLE IF NOT EXISTS live_stream_neighbor (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    body_id TEXT NOT NULL,
    viewer_room_id TEXT NOT NULL,
    body_room_id TEXT NOT NULL,
    viewer_gravity BLOB NOT NULL,
    body_gravity BLOB NOT NULL,
    viewer_speed BLOB NOT NULL,
    body_speed BLOB NOT NULL,
    viewer_rule TEXT NOT NULL,
    body_rule TEXT NOT NULL,
    next_rule TEXT NOT NULL,
    shared_gravity INTEGER NOT NULL,
    simulates INTEGER NOT NULL,
    grants_room INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_neighbor (
    kind,
    node_id,
    viewer_id,
    body_id,
    viewer_room_id,
    body_room_id,
    viewer_gravity,
    body_gravity,
    viewer_speed,
    body_speed,
    viewer_rule,
    body_rule,
    next_rule,
    shared_gravity,
    simulates,
    grants_room,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    body_id,
    viewer_room_id,
    body_room_id,
    viewer_gravity,
    body_gravity,
    viewer_speed,
    body_speed,
    viewer_rule,
    body_rule,
    next_rule,
    shared_gravity,
    simulates,
    grants_room,
    accepted,
    readable
FROM live_stream_neighbor
WHERE node_id = ?
  AND viewer_id = ?
  AND body_id = ?
  AND viewer_room_id = ?
  AND body_room_id = ?
  AND viewer_gravity = ?
  AND body_gravity = ?
  AND viewer_speed = ?
  AND body_speed = ?
  AND viewer_rule = ?
  AND body_rule = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_neighbor table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_neighbor_no_update",
        """
        CREATE TRIGGER live_stream_neighbor_no_update
        BEFORE UPDATE ON live_stream_neighbor
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_neighbor_no_delete",
        """
        CREATE TRIGGER live_stream_neighbor_no_delete
        BEFORE DELETE ON live_stream_neighbor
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


def _rooms(accepted: dict[str, object]) -> tuple[str, str]:
    viewer_room = _plain(accepted, "viewer_room_id")
    body_room = _plain(accepted, "body_room_id")
    if viewer_room == body_room:
        raise ObservationError("history_rewrite")
    return viewer_room, body_room


def _pack(value: object) -> bytes:
    if type(value) is int:
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value):
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _gravity(accepted: dict[str, object], field: str) -> bytes:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    return _pack(accepted[field])


def _speed(accepted: dict[str, object], field: str) -> bytes:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is int and value < 0:
        raise ObservationError("history_rewrite")
    if type(value) is float and (not math.isfinite(value) or value < 0):
        raise ObservationError("history_rewrite")
    return _pack(value)


def _step(accepted: dict[str, object], body_rule: str) -> str:
    if "next_rule" not in accepted:
        return body_rule
    value = accepted["next_rule"]
    if type(value) is not str or value != body_rule:
        raise ObservationError("history_rewrite")
    return body_rule


def _open_line(accepted: dict[str, object]) -> None:
    if "line_open" not in accepted:
        return
    if accepted["line_open"] is not None:
        raise ObservationError("history_rewrite")


def _neighbor_key(accepted: dict[str, object]) -> tuple[object, ...]:
    _open_line(accepted)
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    body_id = _plain(accepted, "body_id")
    viewer_room, body_room = _rooms(accepted)
    body_rule = _plain(accepted, "body_rule")
    return (
        kind,
        node_id,
        viewer_id,
        body_id,
        viewer_room,
        body_room,
        _gravity(accepted, "viewer_gravity"),
        _gravity(accepted, "body_gravity"),
        _speed(accepted, "viewer_speed"),
        _speed(accepted, "body_speed"),
        _plain(accepted, "viewer_rule"),
        body_rule,
        _step(accepted, body_rule),
        _false_bit(accepted, "shared_gravity"),
        _false_bit(accepted, "simulates"),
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
    return conn.execute(_READ, key[1:12]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_neighbor(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    body_id: object,
    viewer_room_id: object,
    body_room_id: object,
    viewer_gravity: object,
    body_gravity: object,
    viewer_speed: object,
    body_speed: object,
    viewer_rule: object,
    body_rule: object,
    next_rule: object,
    line_open: object,
    shared_gravity: object = False,
    joins: object = False,
    grants_room: object = False,
    simulates: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted neighbor. The same eleven do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_neighbor(
        node_id=node_id,
        viewer_id=viewer_id,
        body_id=body_id,
        viewer_room_id=viewer_room_id,
        body_room_id=body_room_id,
        viewer_gravity=viewer_gravity,
        body_gravity=body_gravity,
        viewer_speed=viewer_speed,
        body_speed=body_speed,
        viewer_rule=viewer_rule,
        body_rule=body_rule,
        next_rule=next_rule,
        line_open=line_open,
        shared_gravity=shared_gravity,
        joins=joins,
        grants_room=grants_room,
        simulates=simulates,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _neighbor_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
