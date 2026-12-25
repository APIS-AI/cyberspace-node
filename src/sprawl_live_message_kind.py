"""Store one live message kind after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A kind is written only after check_message_kind accepts it.
This module does not copy those rules.
The row records the kind and whether it is v1, future, ignorable,
delivered, or throttled. Cross-node delivery is not required.
The same kind, delivery bit, and throttle bit do not write again.
A different delivery bit or throttle bit keeps its own row.
A different v1, future, ignorable, cross-node, or readable bit
on that row is history_rewrite and leaves the row.
A server balance and an infinite backlog stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not deliver the envelope.
"""

from __future__ import annotations

import sqlite3

from sprawl_envelope_kind import ObservationError, check_message_kind

_TABLE = "live_message_kind"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "v1",
    "future",
    "ignorable",
    "cross_node_required",
    "delivered",
    "throttled",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_message_kind (
    message_kind TEXT NOT NULL,
    v1 INTEGER NOT NULL,
    future INTEGER NOT NULL,
    ignorable INTEGER NOT NULL,
    cross_node_required INTEGER NOT NULL,
    delivered INTEGER NOT NULL,
    throttled INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (message_kind, delivered, throttled)
)
"""

_INSERT = """
INSERT INTO live_message_kind (
    message_kind, v1, future, ignorable, cross_node_required,
    delivered, throttled, readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT message_kind, v1, future, ignorable, cross_node_required,
       delivered, throttled, readable
FROM live_message_kind
WHERE message_kind = ? AND delivered = ? AND throttled = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_message_kind table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_message_kind_no_update",
        """
        CREATE TRIGGER live_message_kind_no_update
        BEFORE UPDATE ON live_message_kind
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_message_kind_no_delete",
        """
        CREATE TRIGGER live_message_kind_no_delete
        BEFORE DELETE ON live_message_kind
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


def _kind_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    message_kind = accepted.get("message_kind")
    if type(message_kind) is not str or message_kind == "":
        return None
    flags = []
    for name in (
        "v1",
        "future",
        "ignorable",
        "cross_node_required",
        "delivered",
        "throttled",
        "readable",
    ):
        value = accepted.get(name)
        if type(value) is not bool:
            return None
        flags.append(1 if value else 0)
    return (message_kind, *flags)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[5], key[6])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_message_kind(
    conn: sqlite3.Connection,
    *,
    message_kind: object,
    deliver: object = True,
    subscribed: object = True,
    infinite_backlog: object = False,
    throttled: object = False,
    server_balance: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one kind. The same kind and flags do not write again."""
    accepted = check_message_kind(
        message_kind=message_kind,
        deliver=deliver,
        subscribed=subscribed,
        infinite_backlog=infinite_backlog,
        throttled=throttled,
        server_balance=server_balance,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "message_kind" or not _quiet(accepted):
        return accepted
    key = _kind_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
    ):
        raise ObservationError("history_rewrite")
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
