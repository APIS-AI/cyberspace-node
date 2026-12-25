"""Store one live avatar collision after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A collision is written only after check_avatar_collision accepts it.
This module does not copy those rules.
The row records the kind, the room, the mode, that objects do not collide,
and that the row is readable.
The check returns the room, the mode, and the objects bit, so those stay on
the row.
The objects bit is false. The setting is only avatar to avatar.
Objects do not collide.
The modes are avatars pass through and avatars collide.
An object collision stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the room and the mode.
The same room and mode do not write again.
A false flag does not change the row.
Those bits are not the row.
A whitespace room is its own row.
A different room is another row.
A different mode is another row.
A different objects bit for that room and mode is history_rewrite and leaves
the row.
A different readable bit for that room and mode is history_rewrite and leaves
the row.
A kind that is not avatar collision returns without a write.
A room that is missing, not a string, or empty is history_rewrite.
A mode that is missing, not a string, or not a member is history_rewrite.
An objects bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an object collision or a SOL hold is history_rewrite.
A bad room, a bad mode, an object collision, and a dishonest flag stay off
the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not move an avatar.
It does not store an object collision.
It does not store a private key.
The claim is readable.
Objects do not collide.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_avatar_collision import (
    ObservationError,
    check_avatar_collision,
)

_TABLE = "live_avatar_collision"
_KIND = "avatar_collision"
_MODES = (
    "avatars_pass_through",
    "avatars_collide",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "object_collision",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_avatar_collision (
    kind TEXT NOT NULL,
    room_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    objects INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, room_id, mode)
)
"""

_INSERT = """
INSERT INTO live_avatar_collision (
    kind, room_id, mode, objects, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, room_id, mode, objects, readable
FROM live_avatar_collision
WHERE kind = ? AND room_id = ? AND mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_avatar_collision table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_avatar_collision_no_update",
        """
        CREATE TRIGGER live_avatar_collision_no_update
        BEFORE UPDATE ON live_avatar_collision
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_avatar_collision_no_delete",
        """
        CREATE TRIGGER live_avatar_collision_no_delete
        BEFORE DELETE ON live_avatar_collision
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


def _collision_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    room_id = accepted.get("room_id")
    if type(room_id) is not str or room_id == "":
        raise ObservationError("history_rewrite")
    mode = accepted.get("mode")
    if type(mode) is not str or mode not in _MODES:
        raise ObservationError("history_rewrite")
    objects = _bool_bit(accepted, "objects")
    if objects is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        room_id,
        mode,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_avatar_collision(
    conn: sqlite3.Connection,
    *,
    room_id: object,
    mode: object,
    object_collision: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one collision. The same room and mode do not write again."""
    accepted = check_avatar_collision(
        room_id=room_id,
        mode=mode,
        object_collision=object_collision,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _collision_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
