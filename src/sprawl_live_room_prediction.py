"""Store one live room prediction after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A prediction is written only after check_room_prediction accepts it.
This module does not copy those rules.
The row records the kind, the room id, the ghost-until-measured bit, and
that the row is readable.
The check returns the room id and the ghost-until-measured bit, so those
stay on the row.
The ghost-until-measured bit is true.
Anything not yet measured stays on the ghost scaffold.
An unseen count stays off the row.
A static-first bit stays off the row.
A benchmark-all-first bit stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the room id.
The same room does not write again.
A different unseen count does not write again.
A false benchmark-all-first bit does not change the row.
Those values are not the row.
A room id of only spaces is stored as given.
An empty room id is not a row.
A different room id is another row.
A case-different room id is another row.
A different ghost-until-measured bit for that room is history_rewrite and
leaves the row.
A different readable bit for that room is history_rewrite and leaves the row.
A kind that is not a room prediction returns without a write.
A room id that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A ghost-until-measured bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an unseen count, a static-first bit, a
benchmark-all-first bit, a balance, or a SOL hold is history_rewrite when
that value is not false.
A missing unseen count still records the row.
A missing static-first bit still records the row.
A missing benchmark-all-first bit still records the row.
A bad room, a bad count, benchmark first, a stall, and a dishonest flag
stay off the row.
A string subclass room id is bad_room.
It does not pass the check.
A returned room id that is a string subclass is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not enter a room.
It does not benchmark a shard.
It does not store an unseen count.
It does not store a private key.
The claim is readable.
Anything not yet measured stays on the ghost scaffold.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_room_prediction import (
    ObservationError,
    check_room_prediction,
)

_TABLE = "live_room_prediction"
_KIND = "room_prediction"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "unseen_count",
    "static_first",
    "benchmark_all_first",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_room_prediction (
    kind TEXT NOT NULL,
    room_id TEXT NOT NULL,
    ghost_until_measured INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, room_id)
)
"""

_INSERT = """
INSERT INTO live_room_prediction (
    kind, room_id, ghost_until_measured, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, room_id, ghost_until_measured, readable
FROM live_room_prediction
WHERE kind = ? AND room_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_room_prediction table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_room_prediction_no_update",
        """
        CREATE TRIGGER live_room_prediction_no_update
        BEFORE UPDATE ON live_room_prediction
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_room_prediction_no_delete",
        """
        CREATE TRIGGER live_room_prediction_no_delete
        BEFORE DELETE ON live_room_prediction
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


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _true_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not True:
        raise ObservationError("history_rewrite")
    return value


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _prediction_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    room_id = _text(accepted.get("room_id"))
    _true_bit(accepted, "ghost_until_measured")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        room_id,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_room_prediction(
    conn: sqlite3.Connection,
    *,
    room_id: object,
    unseen_count: object,
    static_first: object = True,
    benchmark_all_first: object = False,
    ghost_until_measured: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one room prediction. The same room does not write again."""
    accepted = check_room_prediction(
        room_id=room_id,
        unseen_count=unseen_count,
        static_first=static_first,
        benchmark_all_first=benchmark_all_first,
        ghost_until_measured=ghost_until_measured,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _prediction_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
