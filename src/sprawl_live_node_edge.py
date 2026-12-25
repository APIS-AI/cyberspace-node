"""Store one live node edge after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An edge is written only after check_node_edge accepts it.
This module does not copy those rules.
The row records the kind, the user, the event, that the edge does not eject,
and that the row is readable.
The check returns the user, the event, and the ejects bit, so those stay on
the row.
The ejects bit is false. Walking into an edge blocks. It does not eject.
A user outside valid bounds goes home. That go-home stays off the row.
The blocked bit, the eject bit, and the go-home bit stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the user and the event.
The same user and event do not write again.
A false flag does not change the row.
A go-home on a hit does not change the row.
Repeating a block on a hit does not change the row.
Those bits are not the row.
A whitespace user is its own row.
A different user is another row.
A different event is another row.
The events are a hit, outside bounds, and inside.
A different ejects bit for that user and event is history_rewrite and leaves
the row.
A different readable bit for that user and event is history_rewrite and leaves
the row.
A kind that is not node edge returns without a write.
A user that is missing, not a string, or empty is history_rewrite.
An event that is missing, not a string, or not a member is history_rewrite.
An ejects bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a block, an eject, a go-home, or a SOL hold is
history_rewrite.
A bad user, a bad event, a hit that is not blocked, an eject, a stay outside,
a block that remains, a bad inside, and a dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not eject.
It does not store a block, an eject, or a go-home.
It does not store a private key.
The claim is readable.
Walking into an edge blocks. It does not eject.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_node_edge import (
    ObservationError,
    check_node_edge,
)

_TABLE = "live_node_edge"
_KIND = "node_edge"
_EVENTS = (
    "hit_edge",
    "outside_bounds",
    "inside",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "blocked",
    "eject",
    "go_home",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_node_edge (
    kind TEXT NOT NULL,
    user_id TEXT NOT NULL,
    event TEXT NOT NULL,
    ejects INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, user_id, event)
)
"""

_INSERT = """
INSERT INTO live_node_edge (
    kind, user_id, event, ejects, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, user_id, event, ejects, readable
FROM live_node_edge
WHERE kind = ? AND user_id = ? AND event = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_node_edge table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_node_edge_no_update",
        """
        CREATE TRIGGER live_node_edge_no_update
        BEFORE UPDATE ON live_node_edge
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_node_edge_no_delete",
        """
        CREATE TRIGGER live_node_edge_no_delete
        BEFORE DELETE ON live_node_edge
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


def _edge_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    user_id = accepted.get("user_id")
    if type(user_id) is not str or user_id == "":
        raise ObservationError("history_rewrite")
    event = accepted.get("event")
    if type(event) is not str or event not in _EVENTS:
        raise ObservationError("history_rewrite")
    ejects = _bool_bit(accepted, "ejects")
    if ejects is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        user_id,
        event,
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


def store_node_edge(
    conn: sqlite3.Connection,
    *,
    user_id: object,
    event: object,
    blocked: object = False,
    eject: object = False,
    go_home: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one edge. The same user and event do not write again."""
    accepted = check_node_edge(
        user_id=user_id,
        event=event,
        blocked=blocked,
        eject=eject,
        go_home=go_home,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _edge_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
