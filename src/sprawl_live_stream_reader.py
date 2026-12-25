"""Store one live stream reader after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A reader is written only after check_stream_reader accepts it.
This module does not copy those rules.
The check returns kind stream_reader, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream reach row.
The table is live_stream_reader.
This is not live_stream_reach.
This store does not call that store.
This store does not call the grant store.
The reach row is not replaced.
An agent and a human read the same stream.
The agent reads position, room, and the movement rule, and does not draw.
The human view plugin reads that stream and draws.
The desk stays on the room you stand in.
The live stream is the wider read.
The check does not act, it does not draw, and it does not join.
This store does not act, does not draw, and does not join.
node_id, reader_id, and stream_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
reader stays on the row and is the key.
It is agent or human.
A missing reader is history_rewrite.
An empty reader is history_rewrite.
A reader whose type is not str is history_rewrite.
A string subclass of that reader is history_rewrite.
A reader outside those two is history_rewrite.
Agent and human are different rows.
stood_room_id and desk_room_id stay on the row and are the key.
Each may be null.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A room id whose type is not str, and is not null, is history_rewrite.
A string subclass of that room id is history_rewrite.
Null compares with IS.
The same pair of rooms does not write again.
A named room is another row when both name it.
The desk room stays equal to the stood room.
A desk room that differs from the stood room is history_rewrite.
draws stays on the row and is not the key.
It is false for agent and true for human.
A missing draws still records as that value for the reader.
A draws that is not a bool is history_rewrite.
A draws that does not match the reader is history_rewrite.
wider stays on the row as true and is not the key.
A missing wider still records as true.
False wider, or a wider that is not a bool, is history_rewrite.
acts stays on the row as false and is not the key.
A missing acts still records as false.
True acts, or an acts that is not a bool, is history_rewrite.
pixels_on_node stays on the row as false and is not the key.
A missing pixels_on_node still records as false.
True pixels_on_node, or a pixels_on_node that is not a bool, is
history_rewrite.
A different draws, wider, acts, or pixels_on_node for the same six is
history_rewrite.
reads_position, reads_room, and reads_rule stay off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Uniqueness is node_id, reader_id, stream_id, reader, stood_room_id, and
desk_room_id.
The same six do not write again.
A missing kind still records as stream_reader.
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
It does not act.
It does not draw.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_stream_reader import ObservationError, check_stream_reader

_TABLE = "live_stream_reader"
_KIND = "stream_reader"
_READERS = ("agent", "human")
_OFF_CARD = (
    "reads_position",
    "reads_room",
    "reads_rule",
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
CREATE TABLE IF NOT EXISTS live_stream_reader (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    reader_id TEXT NOT NULL,
    stream_id TEXT NOT NULL,
    reader TEXT NOT NULL,
    stood_room_id TEXT,
    desk_room_id TEXT,
    draws INTEGER NOT NULL,
    wider INTEGER NOT NULL,
    acts INTEGER NOT NULL,
    pixels_on_node INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_reader (
    kind,
    node_id,
    reader_id,
    stream_id,
    reader,
    stood_room_id,
    desk_room_id,
    draws,
    wider,
    acts,
    pixels_on_node,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    reader_id,
    stream_id,
    reader,
    stood_room_id,
    desk_room_id,
    draws,
    wider,
    acts,
    pixels_on_node,
    accepted,
    readable
FROM live_stream_reader
WHERE node_id = ?
  AND reader_id = ?
  AND stream_id = ?
  AND reader = ?
  AND stood_room_id IS ?
  AND desk_room_id IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_reader table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_reader_no_update",
        """
        CREATE TRIGGER live_stream_reader_no_update
        BEFORE UPDATE ON live_stream_reader
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_reader_no_delete",
        """
        CREATE TRIGGER live_stream_reader_no_delete
        BEFORE DELETE ON live_stream_reader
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


def _who(accepted: dict[str, object]) -> str:
    if "reader" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["reader"]
    if type(value) is not str or value not in _READERS:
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


def _rooms(accepted: dict[str, object]) -> tuple[str | None, str | None]:
    stood = _room(accepted, "stood_room_id")
    desk = _room(accepted, "desk_room_id")
    if desk != stood:
        raise ObservationError("history_rewrite")
    return stood, desk


def _draws(accepted: dict[str, object], reader: str) -> int:
    expected = reader == "human"
    if "draws" not in accepted:
        return 1 if expected else 0
    value = accepted["draws"]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _reader_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    reader_id = _plain(accepted, "reader_id")
    stream_id = _plain(accepted, "stream_id")
    reader = _who(accepted)
    _off_card(accepted)
    stood, desk = _rooms(accepted)
    return (
        kind,
        node_id,
        reader_id,
        stream_id,
        reader,
        stood,
        desk,
        _draws(accepted, reader),
        _bit(accepted, "wider"),
        _false_bit(accepted, "acts"),
        _false_bit(accepted, "pixels_on_node"),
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


def store_stream_reader(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    reader_id: object,
    stream_id: object,
    reader: object,
    stood_room_id: object,
    desk_room_id: object,
    reads_position: object,
    reads_room: object,
    reads_rule: object,
    draws: object,
    wider: object,
    joins: object = False,
    acts: object = False,
    pixels_on_node: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reader. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_reader(
        node_id=node_id,
        reader_id=reader_id,
        stream_id=stream_id,
        reader=reader,
        stood_room_id=stood_room_id,
        desk_room_id=desk_room_id,
        reads_position=reads_position,
        reads_room=reads_room,
        reads_rule=reads_rule,
        draws=draws,
        wider=wider,
        joins=joins,
        acts=acts,
        pixels_on_node=pixels_on_node,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _reader_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
