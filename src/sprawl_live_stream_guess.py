"""Store one live stream guess after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A guess is written only after check_stream_guess accepts it.
This module does not copy those rules.
The check returns kind stream_guess, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream fan-out row.
The table is live_stream_guess.
This is not live_stream_fanout.
This store does not call that store.
This store does not call the neighbor store.
The fan-out row is not replaced.
A client may draw ahead between packets.
The guess is not the stored position.
The next packet is the position the node resolved, and it replaces the guess.
A guess that is stored is refused.
The check does not draw.
This store does not draw and it does not join.
node_id and body_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
guess_x, guess_y, and guess_z stay on the row and are the key.
Each one is stored so an int and the same float are different rows.
Pack an int and a float the way sprawl_live_scaffold_shell.py packs a bound.
This store does not call that store.
A missing one of those is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative guess is a row.
Zero is a row.
The check arguments for the packet are packet_x, packet_y, and packet_z.
The return names them position_x, position_y, and position_z.
Those return fields stay on the row and are the key.
Pack them the same way.
A missing one of those is history_rewrite.
A bool is not an int.
A value whose type is not int or float is history_rewrite.
A non-finite float is history_rewrite.
A negative packet position is a row.
Zero is a row.
The guess and the packet may name the same numbers.
That is still one row.
A different number on any of the six is another row.
replaced stays on the row as true and is not the key.
A missing replaced still records as true.
False replaced, or a replaced that is not a bool, is history_rewrite.
resolved stays on the row as true and is not the key.
A missing resolved still records as true.
False resolved, or a resolved that is not a bool, is history_rewrite.
draws stays on the row as false and is not the key.
A missing draws still records as false.
True draws, or a draws that is not a bool, is history_rewrite.
A different replaced, resolved, or draws for the same eight is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
between_packets stays off the row.
The check does not return it.
A planted between_packets is history_rewrite.
A null between_packets still records the row and stays off it.
Uniqueness is node_id, body_id, guess_x, guess_y, guess_z, position_x,
position_y, and position_z.
The same eight do not write again.
A missing kind still records as stream_guess.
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
It does not draw.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_stream_guess import ObservationError, check_stream_guess

_TABLE = "live_stream_guess"
_KIND = "stream_guess"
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
CREATE TABLE IF NOT EXISTS live_stream_guess (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    body_id TEXT NOT NULL,
    guess_x BLOB NOT NULL,
    guess_y BLOB NOT NULL,
    guess_z BLOB NOT NULL,
    position_x BLOB NOT NULL,
    position_y BLOB NOT NULL,
    position_z BLOB NOT NULL,
    replaced INTEGER NOT NULL,
    resolved INTEGER NOT NULL,
    draws INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_guess (
    kind,
    node_id,
    body_id,
    guess_x,
    guess_y,
    guess_z,
    position_x,
    position_y,
    position_z,
    replaced,
    resolved,
    draws,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    body_id,
    guess_x,
    guess_y,
    guess_z,
    position_x,
    position_y,
    position_z,
    replaced,
    resolved,
    draws,
    accepted,
    readable
FROM live_stream_guess
WHERE node_id = ?
  AND body_id = ?
  AND guess_x = ?
  AND guess_y = ?
  AND guess_z = ?
  AND position_x = ?
  AND position_y = ?
  AND position_z = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_guess table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_guess_no_update",
        """
        CREATE TRIGGER live_stream_guess_no_update
        BEFORE UPDATE ON live_stream_guess
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_guess_no_delete",
        """
        CREATE TRIGGER live_stream_guess_no_delete
        BEFORE DELETE ON live_stream_guess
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


def _pack(value: object) -> bytes:
    if type(value) is int:
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value):
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _measure(accepted: dict[str, object], field: str) -> bytes:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    return _pack(accepted[field])


def _between_off(accepted: dict[str, object]) -> None:
    if "between_packets" not in accepted:
        return
    if accepted["between_packets"] is not None:
        raise ObservationError("history_rewrite")


def _guess_key(accepted: dict[str, object]) -> tuple[object, ...]:
    _between_off(accepted)
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    body_id = _plain(accepted, "body_id")
    return (
        kind,
        node_id,
        body_id,
        _measure(accepted, "guess_x"),
        _measure(accepted, "guess_y"),
        _measure(accepted, "guess_z"),
        _measure(accepted, "position_x"),
        _measure(accepted, "position_y"),
        _measure(accepted, "position_z"),
        _bit(accepted, "replaced"),
        _bit(accepted, "resolved"),
        _false_bit(accepted, "draws"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:9]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_guess(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    body_id: object,
    guess_x: object,
    guess_y: object,
    guess_z: object,
    packet_x: object,
    packet_y: object,
    packet_z: object,
    between_packets: object,
    replaced: object,
    resolved: object,
    stored: object = False,
    draws: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted guess. The same eight do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_guess(
        node_id=node_id,
        body_id=body_id,
        guess_x=guess_x,
        guess_y=guess_y,
        guess_z=guess_z,
        packet_x=packet_x,
        packet_y=packet_y,
        packet_z=packet_z,
        between_packets=between_packets,
        replaced=replaced,
        resolved=resolved,
        stored=stored,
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
    key = _guess_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
