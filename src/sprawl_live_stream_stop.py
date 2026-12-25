"""Store one live stream stop after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A stop is written only after check_stream_stop accepts it.
This module does not copy those rules.
The check returns kind stream_stop, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream paint row.
The table is live_stream_stop.
This is not live_stream_paint.
This store does not call that store.
This store does not call the guess store.
The paint row is not replaced.
What a wall stops is the node owner's rule.
A wall in the stream stops a step only when that rule says it does.
A plugin that sets the stop is refused.
The check does not move the body and it does not join.
This store does not move the body and it does not join.
node_id, wall_id, and owner_id stay on the row and are the key.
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
blocking stays on the row and is the key.
It may be true or false.
A missing blocking is history_rewrite.
A blocking whose type is not bool is history_rewrite.
True and false are different rows.
stops stays on the row and is not the key.
It equals blocking.
A missing stops still records as that blocking value.
A stops that is not a bool is history_rewrite.
A stops that does not match blocking is history_rewrite.
in_stream stays on the row as true and is not the key.
A missing in_stream still records as true.
False in_stream, or an in_stream that is not a bool, is history_rewrite.
set_by stays on the row as owner and is not the key.
A missing set_by still records as owner.
A set_by whose type is not str is history_rewrite.
A string subclass of that set_by is history_rewrite.
A set_by that is not owner is history_rewrite.
A string subclass of set_by that the check accepts still records as owner.
moves stays on the row as false and is not the key.
A missing moves still records as false.
True moves, or a moves that is not a bool, is history_rewrite.
A different stops, in_stream, set_by, or moves for the same five is
history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
A non-bool joins that the check accepts still records, and joins stays false
on the return.
Uniqueness is node_id, wall_id, owner_id, room_id, and blocking.
The same five do not write again.
A different owner is another row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as stream_stop.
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
It does not move the body.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_stream_stop import ObservationError, check_stream_stop

_TABLE = "live_stream_stop"
_KIND = "stream_stop"
_SET_BY = "owner"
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
CREATE TABLE IF NOT EXISTS live_stream_stop (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    wall_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    room_id TEXT,
    blocking INTEGER NOT NULL,
    stops INTEGER NOT NULL,
    in_stream INTEGER NOT NULL,
    set_by TEXT NOT NULL,
    moves INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_stop (
    kind,
    node_id,
    wall_id,
    owner_id,
    room_id,
    blocking,
    stops,
    in_stream,
    set_by,
    moves,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    wall_id,
    owner_id,
    room_id,
    blocking,
    stops,
    in_stream,
    set_by,
    moves,
    accepted,
    readable
FROM live_stream_stop
WHERE node_id = ?
  AND wall_id = ?
  AND owner_id = ?
  AND room_id IS ?
  AND blocking = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_stop table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_stop_no_update",
        """
        CREATE TRIGGER live_stream_stop_no_update
        BEFORE UPDATE ON live_stream_stop
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_stop_no_delete",
        """
        CREATE TRIGGER live_stream_stop_no_delete
        BEFORE DELETE ON live_stream_stop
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


def _room(accepted: dict[str, object], field: str) -> str | None:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _blocking(accepted: dict[str, object]) -> int:
    if "blocking" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["blocking"]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _stops(accepted: dict[str, object], blocking: int) -> int:
    if "stops" not in accepted:
        return blocking
    value = accepted["stops"]
    expected = blocking == 1
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return blocking


def _setter(accepted: dict[str, object]) -> str:
    if "set_by" not in accepted:
        return _SET_BY
    value = accepted["set_by"]
    if type(value) is not str or value != _SET_BY:
        raise ObservationError("history_rewrite")
    return _SET_BY


def _stop_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    wall_id = _plain(accepted, "wall_id")
    owner_id = _plain(accepted, "owner_id")
    room_id = _room(accepted, "room_id")
    blocking = _blocking(accepted)
    return (
        kind,
        node_id,
        wall_id,
        owner_id,
        room_id,
        blocking,
        _stops(accepted, blocking),
        _bit(accepted, "in_stream"),
        _setter(accepted),
        _false_bit(accepted, "moves"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:6]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_stop(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    wall_id: object,
    owner_id: object,
    room_id: object,
    blocking: object,
    stops: object,
    in_stream: object,
    set_by: object = "owner",
    moves: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted stop. The same five do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_stop(
        node_id=node_id,
        wall_id=wall_id,
        owner_id=owner_id,
        room_id=room_id,
        blocking=blocking,
        stops=stops,
        in_stream=in_stream,
        set_by=set_by,
        moves=moves,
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
    key = _stop_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
