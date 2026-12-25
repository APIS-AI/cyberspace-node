"""Store one live stream delivery after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A delivery is written only after check_stream_delivery accepts it.
This module does not copy those rules.
The check returns kind stream_delivery, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream write row.
The table is live_stream_delivery.
This is not live_stream_write.
This store does not call that store.
This store does not call the tick store.
The write row is not replaced.
The delivery hook runs after the tick, on the copy for one connection.
A granted plugin can drop a body past visual range, drop speech past
hearing, hide an object, or attach a hint a renderer can draw.
The stored position stays the one the tick wrote.
The check does not rewrite the position.
This store does not rewrite the position.
node_id, connection_id, and body_id stay on the row and are the key.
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
action stays on the row and is the key.
It is carry, drop_body, drop_speech, hide, or hint.
A missing action is history_rewrite.
An empty action is history_rewrite.
An action whose type is not str is history_rewrite.
A string subclass of that action is history_rewrite.
An action outside those five is history_rewrite.
hint stays on the row and is the key.
It may be null.
A missing hint is history_rewrite.
A hint whose type is not str, and is not null, is history_rewrite.
A string subclass of that hint is history_rewrite.
An empty hint is history_rewrite.
A hint longer than 240 characters is history_rewrite.
A hint that is not null when action is not hint is history_rewrite.
A null hint when action is hint is history_rewrite.
Null compares with IS.
The same null hint does not write again.
A named hint is another row.
shared stays on the row as false and is not the key.
A missing shared still records as false.
True shared, or a shared that is not a bool, is history_rewrite.
position_stays stays on the row as true and is not the key.
A missing position_stays still records as true.
False position_stays, or a position_stays that is not a bool, is
history_rewrite.
shown stays on the row and is not the key.
It is true for carry, drop_speech, and hint.
It is false for drop_body and hide.
A missing shown still records as that value for the action.
A shown that is not a bool is history_rewrite.
A shown that does not match the action is history_rewrite.
speech stays on the row and is not the key.
It is true for carry and hint.
It is false for drop_body, drop_speech, and hide.
A missing speech still records as that value for the action.
A speech that is not a bool is history_rewrite.
A speech that does not match the action is history_rewrite.
A different shared, position_stays, shown, or speech for the same nine is
history_rewrite.
granted, after_tick, and rewrites_position stay off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
pixels, skeleton, and camera stay off the row.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Uniqueness is node_id, connection_id, body_id, the three positions,
room_id, action, and hint.
The same nine do not write again.
A missing kind still records as stream_delivery.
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
It does not rewrite the position.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_stream_delivery import ObservationError, check_stream_delivery

_TABLE = "live_stream_delivery"
_KIND = "stream_delivery"
_ACTIONS = ("carry", "drop_body", "drop_speech", "hide", "hint")
_SHOWN = ("carry", "drop_speech", "hint")
_SPEECH = ("carry", "hint")
_MEASURES = (
    "position_x",
    "position_y",
    "position_z",
)
_OFF_CARD = (
    "granted",
    "after_tick",
    "rewrites_position",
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
CREATE TABLE IF NOT EXISTS live_stream_delivery (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    connection_id TEXT NOT NULL,
    body_id TEXT NOT NULL,
    position_x BLOB NOT NULL,
    position_y BLOB NOT NULL,
    position_z BLOB NOT NULL,
    room_id TEXT,
    action TEXT NOT NULL,
    hint TEXT,
    shared INTEGER NOT NULL,
    position_stays INTEGER NOT NULL,
    shown INTEGER NOT NULL,
    speech INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_delivery (
    kind,
    node_id,
    connection_id,
    body_id,
    position_x,
    position_y,
    position_z,
    room_id,
    action,
    hint,
    shared,
    position_stays,
    shown,
    speech,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    connection_id,
    body_id,
    position_x,
    position_y,
    position_z,
    room_id,
    action,
    hint,
    shared,
    position_stays,
    shown,
    speech,
    accepted,
    readable
FROM live_stream_delivery
WHERE node_id = ?
  AND connection_id = ?
  AND body_id = ?
  AND position_x IS ?
  AND position_y IS ?
  AND position_z IS ?
  AND room_id IS ?
  AND action IS ?
  AND hint IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_delivery table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_delivery_no_update",
        """
        CREATE TRIGGER live_stream_delivery_no_update
        BEFORE UPDATE ON live_stream_delivery
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_delivery_no_delete",
        """
        CREATE TRIGGER live_stream_delivery_no_delete
        BEFORE DELETE ON live_stream_delivery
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


def _flag(accepted: dict[str, object], field: str, expected: bool) -> int:
    if field not in accepted:
        return 1 if expected else 0
    value = accepted[field]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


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


def _action(accepted: dict[str, object]) -> str:
    if "action" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["action"]
    if type(value) is not str or value not in _ACTIONS:
        raise ObservationError("history_rewrite")
    return value


def _hint(accepted: dict[str, object], action: str) -> str | None:
    if "hint" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["hint"]
    if action == "hint":
        if type(value) is not str or value == "" or len(value) > 240:
            raise ObservationError("history_rewrite")
        return value
    if value is not None:
        raise ObservationError("history_rewrite")
    return None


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


def _delivery_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    connection_id = _plain(accepted, "connection_id")
    body_id = _plain(accepted, "body_id")
    _off_card(accepted)
    packed = _measures(accepted)
    room_id = _room(accepted)
    action = _action(accepted)
    hint = _hint(accepted, action)
    return (
        kind,
        node_id,
        connection_id,
        body_id,
        *packed,
        room_id,
        action,
        hint,
        _false_bit(accepted, "shared"),
        _bit(accepted, "position_stays"),
        _flag(accepted, "shown", action in _SHOWN),
        _flag(accepted, "speech", action in _SPEECH),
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


def store_stream_delivery(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    connection_id: object,
    body_id: object,
    room_id: object,
    position_x: object,
    position_y: object,
    position_z: object,
    action: object,
    granted: object,
    after_tick: object,
    hint: object = None,
    shared: object = False,
    rewrites_position: object = False,
    joins: object = False,
    pixels: object = False,
    skeleton: object = False,
    camera: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted delivery. The same nine do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_delivery(
        node_id=node_id,
        connection_id=connection_id,
        body_id=body_id,
        room_id=room_id,
        position_x=position_x,
        position_y=position_y,
        position_z=position_z,
        action=action,
        granted=granted,
        after_tick=after_tick,
        hint=hint,
        shared=shared,
        rewrites_position=rewrites_position,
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
    key = _delivery_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
