"""Store one live skeleton movement operation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An operation is written only after check_skeleton_move_ops accepts it.
This module does not copy those rules.
The check returns the operation and the accepted bit, so those stay on the row.
The check does not return a kind, a form, a readable bit, or a stored bit.
The row records the kind, the operation, the accepted bit, and that the row
is readable.
The kind is skeleton_move_ops.
The accepted bit is true.
Section 7.2 is the movement operations.
The operations are inspect current position and state, submit a move intent,
submit a portal traversal intent, resolve the current room from an absolute
position, and reject an invalid move.
A move intent is delta movement or an absolute target.
Both forms are stable.
A portal intent is not an ordinary move.
The form stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the operation.
The same operation does not write again.
A different form does not write again.
Those values are not the row.
The five operations are inspect_state, move_intent, portal_intent,
reject_invalid, and resolve_room.
A different operation is another row.
An operation of only spaces is not a row.
A case-different operation is not a row.
An empty operation is not a row.
A different accepted bit for that operation is history_rewrite and leaves
the row.
A different readable bit for that operation is history_rewrite and leaves
the row.
A kind that is not skeleton move ops returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton move ops returns without a
write.
A kind that is a string subclass of skeleton move ops is history_rewrite.
A returned operation that is missing, not a string, empty, a string
subclass, or not one of the five is history_rewrite.
A string subclass is not a string.
A string subclass of a known operation passes the check and is
history_rewrite.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a form, a balance, a SOL hold, an internal economy, or
plugin object semantics is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A missing form still records the row when the check accepts the operation.
An empty operation is op_missing.
An operation that is not one of the five is op_unknown.
A string subclass of an empty operation is op_missing.
The check refuses a bad operation.
It is not a row.
A move intent with no form is form_missing.
A portal intent with no form is form_missing.
A portal form on a move intent is form_mismatch.
A delta or absolute form on a portal intent is form_mismatch.
An unknown form is form_unknown.
A bad operation, a missing operation, a missing form, a mismatched form,
and an unknown form write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that an operation is valid.
It does not move the participant.
It does not store a form.
It does not store a private key.
The claim is readable.
The operation is one section 7.2 movement operation.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_move_ops import (
    ObservationError,
    check_skeleton_move_ops,
)

_TABLE = "live_skeleton_move_ops"
_KIND = "skeleton_move_ops"
_OPS = frozenset(
    {
        "inspect_state",
        "move_intent",
        "portal_intent",
        "reject_invalid",
        "resolve_room",
    }
)
_CLOSED = (
    "form",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_move_ops (
    kind TEXT NOT NULL,
    operation TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, operation)
)
"""

_INSERT = """
INSERT INTO live_skeleton_move_ops (
    kind, operation, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, operation, accepted, readable
FROM live_skeleton_move_ops
WHERE kind = ? AND operation = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_move_ops table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_move_ops_no_update",
        """
        CREATE TRIGGER live_skeleton_move_ops_no_update
        BEFORE UPDATE ON live_skeleton_move_ops
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_move_ops_no_delete",
        """
        CREATE TRIGGER live_skeleton_move_ops_no_delete
        BEFORE DELETE ON live_skeleton_move_ops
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


def _ops_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    operation = accepted.get("operation")
    if type(operation) is not str or operation not in _OPS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        operation,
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


def store_skeleton_move_ops(
    conn: sqlite3.Connection,
    *,
    operation: object,
    form: object = None,
) -> dict[str, object]:
    """Store one operation. The same operation does not write again."""
    accepted = check_skeleton_move_ops(operation=operation, form=form)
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
    key = _ops_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
