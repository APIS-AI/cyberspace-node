"""Store one live runtime room action after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An action is written only after check_runtime_room accepts it.
This module does not copy those rules.
The check returns the accepted bit, the action, and stored false.
An open action also returns the status.
Archive of a complete room does not return the status.
The accepted bit and the action stay on the row.
The status stays on the row when the check returns it.
stored false still records the row.
It is the check's own return, so the store does not treat it as
history_rewrite.
The row does not have a stored column.
The check does not return a kind or a readable bit.
The row records the kind, the action, the status, the accepted bit, and
that the row is readable.
The kind is runtime_room.
The accepted bit is true.
Section 3 Room Lifecycle is the runtime room.
Actions that can be rows are create, join, leave, complete, and archive.
Statuses the check can return are active and complete.
Delete is silent_delete.
It is not a row.
Archive before the room is complete is archive_before_complete.
An open action on an archived room is room_closed.
An unknown action is action_unknown.
An unknown status is status_unknown.
An empty action or an action that is not a string is action_missing.
An empty status or a status that is not a string is status_missing.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the action and the status.
The eight open pairs are create, join, leave, and complete, each with
active and with complete.
The archive row has no returned status.
That row stores an empty status.
An empty status is not a status the check accepted.
Those nine rows are nine rows.
The same pair does not write again.
create with active and create with complete are two rows.
A different accepted bit for that pair is history_rewrite and leaves the
row.
A different readable bit for that pair is history_rewrite and leaves the
row.
The check uses isinstance on the action and on the status.
A string subclass is a string for the check.
An empty action, including a string subclass of an empty action, is
action_missing.
That refusal is checked before the status.
A string subclass of an open action passes the check, and the returned
action is that subclass.
A returned action that is a string subclass is history_rewrite.
It is not a row.
The store does not add a stricter input rule.
Archive of a complete room returns the literal action archive.
A string subclass of archive is that same row when the status is complete.
A string subclass of delete is silent_delete.
A string subclass of an unknown action is action_unknown.
The order is action_missing, then status_missing, then action_unknown,
then status_unknown, then silent_delete, then archive_before_complete,
then the archive accept, then room_closed.
delete with an unknown status is status_unknown, not silent_delete.
An unknown action with an unknown status is action_unknown.
Archive of active or archived is archive_before_complete.
complete of an archived room is room_closed.
The check returns stored false.
A returned action that is missing, not a string, empty, a string
subclass, or not one of the five is history_rewrite.
A returned status that is empty, not a string, a string subclass, or not
active or complete is history_rewrite.
A missing status still records the row with an empty status.
The real archive result has no status.
A kind that is not runtime room returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime room returns without a
write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime room is history_rewrite.
A plain kind of runtime room on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A missing action, a missing status string, an unknown action, an unknown
status, a silent delete, an early archive, and a closed room write
nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not create, join, leave, complete, archive, or delete a room.
It does not store a private key.
The claim is readable.
The action is one section 3 room action.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_room import (
    ObservationError,
    check_runtime_room,
)

_TABLE = "live_runtime_room"
_KIND = "runtime_room"
_ACTIONS = frozenset({"create", "join", "leave", "complete", "archive"})
_STATUSES = frozenset({"active", "complete"})
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_runtime_room (
    kind TEXT NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, action, status)
)
"""

_INSERT = """
INSERT INTO live_runtime_room (
    kind, action, status, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, action, status, accepted, readable
FROM live_runtime_room
WHERE kind = ? AND action = ? AND status = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_room table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_room_no_update",
        """
        CREATE TRIGGER live_runtime_room_no_update
        BEFORE UPDATE ON live_runtime_room
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_room_no_delete",
        """
        CREATE TRIGGER live_runtime_room_no_delete
        BEFORE DELETE ON live_runtime_room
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
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _room_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    action = accepted.get("action")
    if type(action) is not str or action not in _ACTIONS:
        raise ObservationError("history_rewrite")
    if "status" in accepted:
        status = accepted["status"]
        if type(status) is not str or status not in _STATUSES:
            raise ObservationError("history_rewrite")
    else:
        status = ""
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        action,
        status,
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


def store_runtime_room(
    conn: sqlite3.Connection,
    *,
    action: object,
    status: object,
) -> dict[str, object]:
    """Store one accepted action. The same pair does not write again."""
    accepted = check_runtime_room(action=action, status=status)
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _room_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
