"""Store one live positions wire after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A wire is written only after check_stream_wire accepts it.
This module does not copy those rules.
The check returns kind stream_wire, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stored stream pull row.
The table is live_stream_wire.
This is not live_stored_stream_pull.
This store does not call that store.
The positions pull is not replaced.
Yaw, pitch, action state, heading, and look stay off the row.
Locomotion is walk or run.
Idle is refused.
A still body is a velocity of zero.
A heading for a still body is refused.
A stored pose is refused.
The mode is not a column of the positions row.
room_id null is open node space.
NULL is not an empty room id.
The six coordinates are BLOB so SQLite does not turn an int into a float
or a whole-number float into an int.
An int and the same float are different rows.
Uniqueness is node_id, entity_kind, entity_id, room_id, x, y, z, vx, vy,
vz, movement_mode, and heading_derived.
The same twelve do not write again.
Another coordinate, mode, room, or heading bit is another row.
still, on_the_row, heading_on_wire, look_on_wire, and reads_stored_pose
stay on the row and are not the key.
A different one of those for the same twelve is history_rewrite and leaves
the row.
still is true only when vx, vy, and vz are zero.
Zero and 0.0 are both still.
heading_derived true on a still body is history_rewrite.
A missing kind still records as stream_wire.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not store a pose.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_stream_wire import ObservationError, check_stream_wire

_TABLE = "live_stream_wire"
_KIND = "stream_wire"
_MODES = frozenset({"walk", "run"})
_NUMBERS = ("x", "y", "z", "vx", "vy", "vz")
_FIXED = (
    "on_the_row",
    "heading_on_wire",
    "look_on_wire",
    "reads_stored_pose",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "carries_yaw",
    "carries_pitch",
    "carries_action_state",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_stream_wire (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    entity_kind TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    room_id TEXT,
    x BLOB NOT NULL,
    y BLOB NOT NULL,
    z BLOB NOT NULL,
    vx BLOB NOT NULL,
    vy BLOB NOT NULL,
    vz BLOB NOT NULL,
    movement_mode TEXT NOT NULL,
    still INTEGER NOT NULL,
    heading_derived INTEGER NOT NULL,
    on_the_row INTEGER NOT NULL,
    heading_on_wire INTEGER NOT NULL,
    look_on_wire INTEGER NOT NULL,
    reads_stored_pose INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_wire (
    kind,
    node_id,
    entity_kind,
    entity_id,
    room_id,
    x,
    y,
    z,
    vx,
    vy,
    vz,
    movement_mode,
    still,
    heading_derived,
    on_the_row,
    heading_on_wire,
    look_on_wire,
    reads_stored_pose,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    entity_kind,
    entity_id,
    room_id,
    x,
    y,
    z,
    vx,
    vy,
    vz,
    movement_mode,
    still,
    heading_derived,
    on_the_row,
    heading_on_wire,
    look_on_wire,
    reads_stored_pose,
    accepted,
    readable
FROM live_stream_wire
WHERE node_id = ?
  AND entity_kind = ?
  AND entity_id = ?
  AND room_id IS ?
  AND x IS ?
  AND y IS ?
  AND z IS ?
  AND vx IS ?
  AND vy IS ?
  AND vz IS ?
  AND movement_mode = ?
  AND heading_derived = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_wire table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_wire_no_update",
        """
        CREATE TRIGGER live_stream_wire_no_update
        BEFORE UPDATE ON live_stream_wire
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_wire_no_delete",
        """
        CREATE TRIGGER live_stream_wire_no_delete
        BEFORE DELETE ON live_stream_wire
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


def _numbers(accepted: dict[str, object]) -> tuple[bytes, ...]:
    packed: list[bytes] = []
    raw: list[int | float] = []
    for name in _NUMBERS:
        if name not in accepted or accepted[name] is None:
            raise ObservationError("history_rewrite")
        value = accepted[name]
        raw.append(value)  # type: ignore[arg-type]
        packed.append(_pack(value))
    return tuple(packed), raw


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _wire_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    entity_kind = _plain(accepted, "entity_kind")
    entity_id = _plain(accepted, "entity_id")
    room_id = _room(accepted)
    packed, raw = _numbers(accepted)
    if "movement_mode" not in accepted:
        raise ObservationError("history_rewrite")
    mode = accepted["movement_mode"]
    if type(mode) is not str or mode not in _MODES:
        raise ObservationError("history_rewrite")
    if "still" not in accepted or type(accepted["still"]) is not bool:
        raise ObservationError("history_rewrite")
    still = raw[3] == 0 and raw[4] == 0 and raw[5] == 0
    if accepted["still"] is not still:
        raise ObservationError("history_rewrite")
    if "heading_derived" not in accepted or type(accepted["heading_derived"]) is not bool:
        raise ObservationError("history_rewrite")
    derived = accepted["heading_derived"]
    if derived and still:
        raise ObservationError("history_rewrite")
    fixed = tuple(_false_bit(accepted, name) for name in _FIXED)
    return (
        kind,
        node_id,
        entity_kind,
        entity_id,
        room_id,
        *packed,
        mode,
        1 if still else 0,
        1 if derived else 0,
        *fixed,
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:12] + (key[13],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_wire(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    entity_kind: object,
    entity_id: object,
    room_id: object,
    x: object,
    y: object,
    z: object,
    vx: object,
    vy: object,
    vz: object,
    movement_mode: object,
    on_the_row: object = False,
    carries_yaw: object = False,
    carries_pitch: object = False,
    carries_action_state: object = False,
    heading_on_wire: object = False,
    look_on_wire: object = False,
    heading_derived: object = False,
    reads_stored_pose: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted wire. The same twelve do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_wire(
        node_id=node_id,
        entity_kind=entity_kind,
        entity_id=entity_id,
        room_id=room_id,
        x=x,
        y=y,
        z=z,
        vx=vx,
        vy=vy,
        vz=vz,
        movement_mode=movement_mode,
        on_the_row=on_the_row,
        carries_yaw=carries_yaw,
        carries_pitch=carries_pitch,
        carries_action_state=carries_action_state,
        heading_on_wire=heading_on_wire,
        look_on_wire=look_on_wire,
        heading_derived=heading_derived,
        reads_stored_pose=reads_stored_pose,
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
    key = _wire_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
