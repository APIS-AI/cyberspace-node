"""Store one live presence-gate claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_presence_gate accepts it.
This module does not copy those rules.
The row records the kind, that the gate delivers, and that the row is
readable.
The check returns the delivers bit, so it stays on the row.
The presence flag, the visibility flag, the join state, the event kind,
the confirmation state, the participant room, the event room, the broader
visibility flag, the moderation flag, and the anonymous-observation flag
stay off the row.
There is one accepted row.
The same claim does not write again.
A room message, a presence event, an object event, and a movement event
are the same row.
Another room with broader visibility is the same row.
Another room with moderation authority is the same row.
A different delivers bit or readable bit on that row is history_rewrite
and leaves the row.
A kind that is not a presence gate returns without a write.
A delivers bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a room, an event kind, a join, a confirmation, a
presence flag, a visibility flag, broader visibility, moderation, or
anonymous observation is history_rewrite.
An unconfirmed presence, an unconfirmed visibility, a pending join, a
stopped confirmation, another room, anonymous observation, a bad join, a
bad confirmation, a bad event, a dishonest flag, and a hold of SOL stay
off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store a private key.
It does not read, write, or generate a private key.
It does not deliver an event and it does not join a room.
Login alone is not enough to deliver a room event.
"""

from __future__ import annotations

import sqlite3

from sprawl_presence_gate import (
    ObservationError,
    check_presence_gate,
)

_TABLE = "live_presence_gate"
_KIND = "presence_gate"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "presence_confirmed",
    "visibility_confirmed",
    "join_state",
    "event_kind",
    "confirmation_state",
    "participant_room",
    "event_room",
    "broader_visibility",
    "moderation_authority",
    "anonymous_observation",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_presence_gate (
    kind TEXT NOT NULL,
    delivers INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_presence_gate (
    kind, delivers, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, delivers, readable
FROM live_presence_gate
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_presence_gate table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_presence_gate_no_update",
        """
        CREATE TRIGGER live_presence_gate_no_update
        BEFORE UPDATE ON live_presence_gate
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_presence_gate_no_delete",
        """
        CREATE TRIGGER live_presence_gate_no_delete
        BEFORE DELETE ON live_presence_gate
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


def _gate_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    delivers = _bool_bit(accepted, "delivers")
    readable = _bool_bit(accepted, "readable")
    if delivers is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 1, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_presence_gate(
    conn: sqlite3.Connection,
    *,
    presence_confirmed: object,
    visibility_confirmed: object,
    join_state: object,
    event_kind: object,
    confirmation_state: object,
    participant_room: object,
    event_room: object,
    broader_visibility: object = False,
    moderation_authority: object = False,
    anonymous_observation: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_presence_gate(
        presence_confirmed=presence_confirmed,
        visibility_confirmed=visibility_confirmed,
        join_state=join_state,
        event_kind=event_kind,
        confirmation_state=confirmation_state,
        participant_room=participant_room,
        event_room=event_room,
        broader_visibility=broader_visibility,
        moderation_authority=moderation_authority,
        anonymous_observation=anonymous_observation,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _gate_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
