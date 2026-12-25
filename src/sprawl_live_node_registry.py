"""Store one live node-registry claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_node_registry accepts it.
This module does not copy those rules.
The row records the kind, that the node was not registered here, and
that the row is readable.
The node id and the endpoint are on the check result and stay off the row.
Capabilities, reachability, metadata, and a relay role stay off the row.
A private-internals claim, a room transcript, local tool behavior, and
a private key stay off the row.
The same claim does not write again.
A different registered bit or readable bit on that row is history_rewrite
and leaves the row.
A kind that is not node registry returns without a write.
A registered bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A bad node, a bad endpoint, bad capabilities, a bad reachable flag,
bad metadata, a bad relay role, a private-internals claim, a room
transcript, local tool behavior, a private key, a dishonest flag, and
a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not register a node.
It does not open a socket.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_node_registry import (
    ObservationError,
    check_node_registry,
)

_TABLE = "live_node_registry"
_KIND = "node_registry"
_QUIET = (
    "stored",
    "readable",
    "registered",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_node_registry (
    kind TEXT NOT NULL,
    registered INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_node_registry (
    kind, registered, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, registered, readable
FROM live_node_registry
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_node_registry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_node_registry_no_update",
        """
        CREATE TRIGGER live_node_registry_no_update
        BEFORE UPDATE ON live_node_registry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_node_registry_no_delete",
        """
        CREATE TRIGGER live_node_registry_no_delete
        BEFORE DELETE ON live_node_registry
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


def _storage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    registered = _bool_bit(accepted, "registered")
    readable = _bool_bit(accepted, "readable")
    if registered is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 0, 1)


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


def store_node_registry(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    endpoint: object,
    capabilities: object,
    reachable: object,
    metadata: object,
    relay_role: object = None,
    tracks_private_internals: object = False,
    tracks_room_transcript: object = False,
    tracks_local_tool_behavior: object = False,
    includes_private_key: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_node_registry(
        node_id=node_id,
        endpoint=endpoint,
        capabilities=capabilities,
        reachable=reachable,
        metadata=metadata,
        relay_role=relay_role,
        tracks_private_internals=tracks_private_internals,
        tracks_room_transcript=tracks_room_transcript,
        tracks_local_tool_behavior=tracks_local_tool_behavior,
        includes_private_key=includes_private_key,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _storage_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
