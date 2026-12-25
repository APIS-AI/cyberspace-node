"""Store one live inbox-collect claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_inbox_collect accepts it.
This module does not copy those rules.
The row records the kind, the taken count, the pending remaining count,
the matching remaining count, and that the row is readable.
The check returns those counts, so they stay on the row.
The limit, the pending input, the room filter, the event-kind filter,
the node-backlog flag, the force-full-read flag, and the high-volume
flag stay off the row.
Uniqueness is the taken count and the pending remaining count.
The same counts do not write again.
A filter does not change the row.
A limit that covers the same pending is the same row.
An explicit full drain of that same pending is the same row.
A different taken count is another row.
A different remaining count is another row.
An empty inbox is a row.
The matching remaining count equals the pending remaining count.
A different matching count for that pair is history_rewrite and leaves
the row.
A different readable bit for that pair is history_rewrite and leaves
the row.
A kind that is not an inbox collect returns without a write.
A taken count that is missing, not an int, a bool, or negative is
history_rewrite.
A pending remaining count that is missing, not an int, a bool, or
negative is history_rewrite.
A matching count that is missing, not an int, or not equal to the
pending remaining count is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a limit, a pending input, a room filter, an
event-kind filter, a node backlog, a forced full read, or a high-volume
flag is history_rewrite.
A bad limit, a bad pending count, a bad filter, a node-owned backlog,
a forced full read, a high-volume invalid claim, a dishonest flag, a
private key, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not collect mail and it does not mark mail consumed.
It does not store a private key.
It does not read, write, or generate a private key.
A bounded pull leaves the rest pending.
An explicit full drain is the caller's choice.
A forced full read is refused.
The node does not own the backlog.
"""

from __future__ import annotations

import sqlite3

from sprawl_inbox_collect import (
    ObservationError,
    check_inbox_collect,
)

_TABLE = "live_inbox_collect"
_KIND = "inbox_collect"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "limit",
    "pending",
    "room_id",
    "event_kinds",
    "node_owns_backlog",
    "force_full_read",
    "high_volume_invalid",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "includes_private_key",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_inbox_collect (
    kind TEXT NOT NULL,
    taken INTEGER NOT NULL,
    pending_remaining INTEGER NOT NULL,
    pending_matching_remaining INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, taken, pending_remaining)
)
"""

_INSERT = """
INSERT INTO live_inbox_collect (
    kind, taken, pending_remaining, pending_matching_remaining, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, taken, pending_remaining, pending_matching_remaining, readable
FROM live_inbox_collect
WHERE kind = ? AND taken = ? AND pending_remaining = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inbox_collect table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inbox_collect_no_update",
        """
        CREATE TRIGGER live_inbox_collect_no_update
        BEFORE UPDATE ON live_inbox_collect
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inbox_collect_no_delete",
        """
        CREATE TRIGGER live_inbox_collect_no_delete
        BEFORE DELETE ON live_inbox_collect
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


def _count(accepted: dict[str, object], name: str) -> int:
    value = accepted.get(name)
    if type(value) is not int or value < 0:
        raise ObservationError("history_rewrite")
    return value


def _collect_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    taken = _count(accepted, "taken")
    remaining = _count(accepted, "pending_remaining")
    matching = _count(accepted, "pending_matching_remaining")
    if matching != remaining:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, taken, remaining, matching, 1)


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


def store_inbox_collect(
    conn: sqlite3.Connection,
    *,
    limit: object,
    pending: object,
    room_id: object = None,
    event_kinds: object = None,
    node_owns_backlog: object = False,
    force_full_read: object = False,
    high_volume_invalid: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    includes_private_key: object = False,
) -> dict[str, object]:
    """Store one claim. The same counts do not write again."""
    accepted = check_inbox_collect(
        limit=limit,
        pending=pending,
        room_id=room_id,
        event_kinds=event_kinds,
        node_owns_backlog=node_owns_backlog,
        force_full_read=force_full_read,
        high_volume_invalid=high_volume_invalid,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        includes_private_key=includes_private_key,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _collect_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
