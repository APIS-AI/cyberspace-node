"""Store one live chat binding after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A binding is written only after check_chat_binding accepts it.
This module does not copy those rules.
The row records the kind, the participant, the room, the mode, the target,
that chat is not a direct message, and that the row is readable.
The check returns the participant, the room, the mode, the target, and the
direct bit, so those stay on the row.
The direct bit is false. A direct message is not a room.
Chat follows the room they stand in.
The modes are room private and node main.
Room private names the room. Node main names the node main.
Presence, a pending join, a session-only binding, a moderator, node presence,
a shared location, and a direct message treated as a room stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the participant, the room, and the mode.
The same participant, room, and mode do not write again.
A false flag does not change the row.
A visible moderator does not change the row.
A shared location on that moderator does not change the row.
Those bits are not the row.
A whitespace participant is its own row.
A whitespace room is its own row.
A different participant is another row.
A different room is another row.
A different mode is another row.
A different target for that participant, room, and mode is history_rewrite and
leaves the row.
A different direct bit for that participant, room, and mode is history_rewrite
and leaves the row.
A different readable bit for that participant, room, and mode is
history_rewrite and leaves the row.
A kind that is not chat binding returns without a write.
A participant that is missing, not a string, or empty is history_rewrite.
A room that is missing, not a string, or empty is history_rewrite.
A mode that is missing, not a string, or not a member is history_rewrite.
A target that is missing, not a string, or not the target that mode names is
history_rewrite.
A direct bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names presence, a pending join, a session-only binding, a
moderator, a shared location, a direct message as a room, or a SOL hold is
history_rewrite.
A bad participant, a bad room, a bad mode, a bad target, a direct message as a
room, a missing presence, a pending delivery, a session-only binding, a
location leak, a hidden moderator, and a dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not treat a direct message as a room.
It does not store presence, a moderator, or a shared location.
It does not store a private key.
The claim is readable.
Chat is not a direct message.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_chat_binding import (
    ObservationError,
    check_chat_binding,
)

_TABLE = "live_chat_binding"
_KIND = "chat_binding"
_MODES = {
    "room_private": "room",
    "node_main": "node_main",
}
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "presence_confirmed",
    "pending_join",
    "session_only",
    "moderator",
    "in_node_presence",
    "location_shared",
    "dm_as_room",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_chat_binding (
    kind TEXT NOT NULL,
    participant_id TEXT NOT NULL,
    room_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    target TEXT NOT NULL,
    direct INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, participant_id, room_id, mode)
)
"""

_INSERT = """
INSERT INTO live_chat_binding (
    kind, participant_id, room_id, mode, target, direct, readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, participant_id, room_id, mode, target, direct, readable
FROM live_chat_binding
WHERE kind = ? AND participant_id = ? AND room_id = ? AND mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_chat_binding table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_chat_binding_no_update",
        """
        CREATE TRIGGER live_chat_binding_no_update
        BEFORE UPDATE ON live_chat_binding
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_chat_binding_no_delete",
        """
        CREATE TRIGGER live_chat_binding_no_delete
        BEFORE DELETE ON live_chat_binding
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


def _binding_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    participant_id = accepted.get("participant_id")
    if type(participant_id) is not str or participant_id == "":
        raise ObservationError("history_rewrite")
    room_id = accepted.get("room_id")
    if type(room_id) is not str or room_id == "":
        raise ObservationError("history_rewrite")
    mode = accepted.get("mode")
    if type(mode) is not str or mode not in _MODES:
        raise ObservationError("history_rewrite")
    target = accepted.get("target")
    if type(target) is not str or target != _MODES[mode]:
        raise ObservationError("history_rewrite")
    direct = _bool_bit(accepted, "direct")
    if direct is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        participant_id,
        room_id,
        mode,
        target,
        0,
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
        (key[0], key[1], key[2], key[3]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_chat_binding(
    conn: sqlite3.Connection,
    *,
    participant_id: object,
    room_id: object,
    mode: object,
    target: object,
    presence_confirmed: object = False,
    pending_join: object = False,
    session_only: object = False,
    moderator: object = False,
    in_node_presence: object = False,
    location_shared: object = False,
    dm_as_room: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one binding. The same participant, room, and mode do not write again."""
    accepted = check_chat_binding(
        participant_id=participant_id,
        room_id=room_id,
        mode=mode,
        target=target,
        presence_confirmed=presence_confirmed,
        pending_join=pending_join,
        session_only=session_only,
        moderator=moderator,
        in_node_presence=in_node_presence,
        location_shared=location_shared,
        dm_as_room=dm_as_room,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _binding_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
