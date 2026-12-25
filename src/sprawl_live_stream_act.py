"""Store one live stream act after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An act is written only after check_stream_act accepts it.
This module does not copy those rules.
The check returns kind stream_act, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream stop row.
The table is live_stream_act.
This is not live_stream_stop.
This store does not call that store.
This store does not call the paint store.
The stop row is not replaced.
An agent names an action from the position, the room, and the movement rule.
The action names the room on the record.
The room the agent stands in can differ, and the action does not move that stand.
The check does not perform the action, it does not draw, and it does not join.
This store does not perform the action, it does not draw, it does not join,
and it does not move the stand.
node_id, reader_id, body_id, and movement_rule stay on the row and are the key.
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
stood_room_id stays on the row and is the key.
It may be null.
It may differ from room_id.
A missing stood_room_id is history_rewrite.
An empty stood_room_id is history_rewrite.
A stood room whose type is not str, and is not null, is history_rewrite.
A string subclass of that stood room is history_rewrite.
Null compares with IS.
The same null stood room does not write again.
A different stood room is another row.
action_room_id stays on the row and is not the key.
It equals room_id, including null.
A missing action_room_id still records as that room value.
An empty action_room_id is history_rewrite.
An action room whose type is not str, and is not null, is history_rewrite.
A string subclass of that action room is history_rewrite.
An action room that does not match room_id is history_rewrite.
acts stays on the row as true and is not the key.
A missing acts still records as true.
False acts, or an acts that is not a bool, is history_rewrite.
performs stays on the row as false and is not the key.
A missing performs still records as false.
True performs, or a performs that is not a bool, is history_rewrite.
draws stays on the row as false and is not the key.
A missing draws still records as false.
True draws, or a draws that is not a bool, is history_rewrite.
moves_stand stays on the row as false and is not the key.
A missing moves_stand still records as false.
True moves_stand, or a moves_stand that is not a bool, is history_rewrite.
A different action_room_id, acts, performs, draws, or moves_stand for the
same six is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
A non-bool joins that the check accepts still records, and joins stays false
on the return.
reads_position, reads_room, and reads_rule stay off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Uniqueness is node_id, reader_id, body_id, room_id, stood_room_id, and
movement_rule.
The same six do not write again.
A different reader is another row.
A different body is another row.
A different rule is another row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as stream_act.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not perform the action.
It does not draw.
It does not move the stand.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_stream_act import ObservationError, check_stream_act

_TABLE = "live_stream_act"
_KIND = "stream_act"
_FACTS = ("reads_position", "reads_room", "reads_rule")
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
CREATE TABLE IF NOT EXISTS live_stream_act (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    reader_id TEXT NOT NULL,
    body_id TEXT NOT NULL,
    room_id TEXT,
    stood_room_id TEXT,
    movement_rule TEXT NOT NULL,
    action_room_id TEXT,
    acts INTEGER NOT NULL,
    performs INTEGER NOT NULL,
    draws INTEGER NOT NULL,
    moves_stand INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_act (
    kind,
    node_id,
    reader_id,
    body_id,
    room_id,
    stood_room_id,
    movement_rule,
    action_room_id,
    acts,
    performs,
    draws,
    moves_stand,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    reader_id,
    body_id,
    room_id,
    stood_room_id,
    movement_rule,
    action_room_id,
    acts,
    performs,
    draws,
    moves_stand,
    accepted,
    readable
FROM live_stream_act
WHERE node_id = ?
  AND reader_id = ?
  AND body_id = ?
  AND room_id IS ?
  AND stood_room_id IS ?
  AND movement_rule = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_act table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_act_no_update",
        """
        CREATE TRIGGER live_stream_act_no_update
        BEFORE UPDATE ON live_stream_act
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_act_no_delete",
        """
        CREATE TRIGGER live_stream_act_no_delete
        BEFORE DELETE ON live_stream_act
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


def _facts_off(accepted: dict[str, object]) -> None:
    for name in _FACTS:
        if name not in accepted:
            continue
        if accepted[name] is not None:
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


def _room(accepted: dict[str, object], field: str) -> str | None:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _action_room(
    accepted: dict[str, object],
    room_id: str | None,
) -> str | None:
    if "action_room_id" not in accepted:
        return room_id
    value = accepted["action_room_id"]
    if room_id is None:
        if value is not None:
            raise ObservationError("history_rewrite")
        return None
    if type(value) is not str or value == "" or value != room_id:
        raise ObservationError("history_rewrite")
    return value


def _act_key(accepted: dict[str, object]) -> tuple[object, ...]:
    _facts_off(accepted)
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    reader_id = _plain(accepted, "reader_id")
    body_id = _plain(accepted, "body_id")
    room_id = _room(accepted, "room_id")
    stood_room_id = _room(accepted, "stood_room_id")
    movement_rule = _plain(accepted, "movement_rule")
    return (
        kind,
        node_id,
        reader_id,
        body_id,
        room_id,
        stood_room_id,
        movement_rule,
        _action_room(accepted, room_id),
        _bit(accepted, "acts"),
        _false_bit(accepted, "performs"),
        _false_bit(accepted, "draws"),
        _false_bit(accepted, "moves_stand"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_act(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    reader_id: object,
    body_id: object,
    room_id: object,
    action_room_id: object,
    stood_room_id: object,
    movement_rule: object,
    reads_position: object,
    reads_room: object,
    reads_rule: object,
    acts: object,
    performs: object = False,
    moves_stand: object = False,
    draws: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted act. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_act(
        node_id=node_id,
        reader_id=reader_id,
        body_id=body_id,
        room_id=room_id,
        action_room_id=action_room_id,
        stood_room_id=stood_room_id,
        movement_rule=movement_rule,
        reads_position=reads_position,
        reads_room=reads_room,
        reads_rule=reads_rule,
        acts=acts,
        performs=performs,
        moves_stand=moves_stand,
        draws=draws,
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
    key = _act_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
