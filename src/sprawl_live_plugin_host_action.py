"""Store one live plugin-host-action claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_host_action accepts it.
This module does not copy those rules.
The row records the kind, the action id, the target room, that the call is
not executed, that the call is not final, and that the row is readable.
The check returns the action id, the target room, the executed bit, and the
final bit, so those stay on the row.
A final claim, a hidden call, and a permission bypass stay off the row.
Uniqueness is the action id and the target room.
The same action id and the same target room do not write again.
A false flag does not change the row.
A different action id is another row.
A different target room is another row.
An allow and a deny of the same room are two rows.
An allow of one room and an allow of another room are two rows.
An action that is not cataloged is not a row.
A bad target is not a row.
A final claim is not a row.
A hidden call is not a row.
A permission bypass is not a row.
A different executed bit for that pair is history_rewrite and leaves the row.
A different final bit for that pair is history_rewrite and leaves the row.
A different readable bit for that pair is history_rewrite and leaves the row.
A kind that is not plugin host action returns without a write.
An action id that is missing, not a string, empty, or not cataloged is
history_rewrite.
A target room that is missing, not a string, or empty is history_rewrite.
An executed bit that is missing, not a bool, or not false is history_rewrite.
A final bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a final claim, a hidden call, or a permission bypass is
history_rewrite.
An action that is not cataloged, a bad target, a final claim, a hidden call,
a permission bypass, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not execute the action and it does not join a room.
It does not store a private key.
It does not read, write, or generate a private key.
The catalog is room.allow_join and room.deny_join.
The call is not executed.
The call is not final.
A hidden call is refused.
A permission bypass is refused.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_host_action import (
    ObservationError,
    check_plugin_host_action,
)

_TABLE = "live_plugin_host_action"
_KIND = "plugin_host_action"
_ACTIONS = ("room.allow_join", "room.deny_join")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "assumes_final",
    "hidden_call",
    "bypasses_permission",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_host_action (
    kind TEXT NOT NULL,
    action_id TEXT NOT NULL,
    target_room_id TEXT NOT NULL,
    executed INTEGER NOT NULL,
    final INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, action_id, target_room_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_host_action (
    kind, action_id, target_room_id, executed, final, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, action_id, target_room_id, executed, final, readable
FROM live_plugin_host_action
WHERE kind = ? AND action_id = ? AND target_room_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_host_action table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_host_action_no_update",
        """
        CREATE TRIGGER live_plugin_host_action_no_update
        BEFORE UPDATE ON live_plugin_host_action
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_host_action_no_delete",
        """
        CREATE TRIGGER live_plugin_host_action_no_delete
        BEFORE DELETE ON live_plugin_host_action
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


def _action_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    action_id = accepted.get("action_id")
    if type(action_id) is not str or action_id not in _ACTIONS:
        raise ObservationError("history_rewrite")
    target_room_id = accepted.get("target_room_id")
    if type(target_room_id) is not str or target_room_id == "":
        raise ObservationError("history_rewrite")
    executed = _bool_bit(accepted, "executed")
    if executed is not False:
        raise ObservationError("history_rewrite")
    final = _bool_bit(accepted, "final")
    if final is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        action_id,
        target_room_id,
        0,
        0,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_host_action(
    conn: sqlite3.Connection,
    *,
    action_id: object,
    target_room_id: object,
    assumes_final: object = False,
    hidden_call: object = False,
    bypasses_permission: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same action and target room do not write again."""
    accepted = check_plugin_host_action(
        action_id=action_id,
        target_room_id=target_room_id,
        assumes_final=assumes_final,
        hidden_call=hidden_call,
        bypasses_permission=bypasses_permission,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _action_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
