"""Store one live ALH input scope after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An input scope is written only after check_alh_input_scope accepts it.
This module does not copy those rules.
The row records the kind, the bundle, the signal, the explicit bit, and that
the row is readable.
The check returns the bundle, the signal, and the explicit bit, so those stay
on the row.
The explicit bit is true.
The scope is explicit.
The signals are on_collision, proximity_trigger, proximity_tag_match,
state_delta_available, telemetry_threshold_crossed, and local_time_tick.
A grant stays off the row.
A room graph stays off the row.
A participant list stays off the row.
A raw identity stays off the row.
An object query stays off the row.
Room history stays off the row.
The governor's decision stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the bundle and the signal.
The same bundle and signal do not write again.
A granted signal does not write again.
A false room graph does not write again.
A false participant list does not write again.
A false raw identity does not write again.
A false object query does not write again.
A false room history does not write again.
The governor deciding does not write again.
A false flag does not change the row.
Those bits are not the row.
A bundle id of only spaces is stored as given.
An empty bundle is not a row.
A signal that is not one of the six is not a row.
A different bundle is another row.
A different signal is another row.
A different explicit bit for that bundle and signal is history_rewrite and
leaves the row.
A different readable bit for that bundle and signal is history_rewrite and
leaves the row.
A kind that is not an ALH input scope returns without a write.
A bundle that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A signal that is missing, not a string, or not one of the six is
history_rewrite.
An explicit bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a grant, a room graph, a participant list, a raw identity,
an object query, room history, the governor's decision, a balance, or a SOL
hold is history_rewrite when that value is not false.
A missing granted bit still records the row.
A missing room graph still records the row.
A bad bundle, a bad signal, a denied signal, a room graph, a participant list,
a raw identity, an object query, room history, a bundle that decides, and a
dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not subscribe to a signal.
It does not store a grant.
It does not store a room graph.
It does not store a participant list.
It does not store a raw identity.
It does not store an object query.
It does not store room history.
It does not store the governor's decision.
It does not store a private key.
The claim is readable.
The scope is explicit.
The governor decides.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_input_scope import (
    ObservationError,
    check_alh_input_scope,
)

_TABLE = "live_alh_input_scope"
_KIND = "alh_input_scope"
_SIGNALS = (
    "on_collision",
    "proximity_trigger",
    "proximity_tag_match",
    "state_delta_available",
    "telemetry_threshold_crossed",
    "local_time_tick",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "granted",
    "room_graph",
    "participant_enum",
    "raw_identity",
    "object_query",
    "room_history",
    "governor_decides",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_input_scope (
    kind TEXT NOT NULL,
    bundle_id TEXT NOT NULL,
    signal TEXT NOT NULL,
    explicit INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, bundle_id, signal)
)
"""

_INSERT = """
INSERT INTO live_alh_input_scope (
    kind, bundle_id, signal, explicit, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, bundle_id, signal, explicit, readable
FROM live_alh_input_scope
WHERE kind = ? AND bundle_id = ? AND signal = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_input_scope table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_input_scope_no_update",
        """
        CREATE TRIGGER live_alh_input_scope_no_update
        BEFORE UPDATE ON live_alh_input_scope
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_input_scope_no_delete",
        """
        CREATE TRIGGER live_alh_input_scope_no_delete
        BEFORE DELETE ON live_alh_input_scope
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


def _bundle(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _signal(value: object) -> str:
    if type(value) is not str or value not in _SIGNALS:
        raise ObservationError("history_rewrite")
    return value


def _scope_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    bundle_id = _bundle(accepted.get("bundle_id"))
    signal = _signal(accepted.get("signal"))
    _true_bit(accepted, "explicit")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        bundle_id,
        signal,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_alh_input_scope(
    conn: sqlite3.Connection,
    *,
    bundle_id: object,
    signal: object,
    granted: object = True,
    room_graph: object = False,
    participant_enum: object = False,
    raw_identity: object = False,
    object_query: object = False,
    room_history: object = False,
    governor_decides: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one input scope. The same bundle and signal do not write again."""
    accepted = check_alh_input_scope(
        bundle_id=bundle_id,
        signal=signal,
        granted=granted,
        room_graph=room_graph,
        participant_enum=participant_enum,
        raw_identity=raw_identity,
        object_query=object_query,
        room_history=room_history,
        governor_decides=governor_decides,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _scope_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
