"""Store one live streaming-boundary claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_streaming_boundary accepts it.
This module does not copy those rules.
The row records the kind, that the stream does not relay across nodes, that
cadence is runtime, and that the row is readable.
The check returns the relays bit and the cadence, so those stay on the row.
The local-stream bit, the cross-node flag, the embedded-stream flag, the
node-cadence flag, the multiplex flag, the pipe count, and the auth-context
count stay off the row.
There is one accepted row.
The same claim does not write again.
A local stream and a stream that is not local are the same row.
One pipe and one auth context are the same row.
A different relays bit, cadence, or readable bit on that row is
history_rewrite and leaves the row.
A kind that is not a streaming boundary returns without a write.
A relays bit that is missing, not a bool, or not false is history_rewrite.
A cadence that is missing, not a string, or not runtime is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a local stream, a cross-node relay, an embedded stream,
a node cadence, a multiplex requirement, a pipe count, or an auth-context
count is history_rewrite.
A cross-node relay, an embedded stream, a node cadence, a multiplex
requirement, a pipe count that is not one, an auth-context count that is
not one, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not open a stream and it does not relay across nodes.
It does not store a private key.
It does not read, write, or generate a private key.
A stream stays local. Cadence stays with the runtime.
"""

from __future__ import annotations

import sqlite3

from sprawl_streaming_boundary import (
    ObservationError,
    check_streaming_boundary,
)

_TABLE = "live_streaming_boundary"
_KIND = "streaming_boundary"
_CADENCE = "runtime"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "local_stream",
    "cross_node_relay",
    "embedded_in_protocol",
    "node_owns_cadence",
    "multiplex_required",
    "pipes",
    "auth_contexts",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_streaming_boundary (
    kind TEXT NOT NULL,
    relays_cross_node INTEGER NOT NULL,
    cadence TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_streaming_boundary (
    kind, relays_cross_node, cadence, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, relays_cross_node, cadence, readable
FROM live_streaming_boundary
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_streaming_boundary table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_streaming_boundary_no_update",
        """
        CREATE TRIGGER live_streaming_boundary_no_update
        BEFORE UPDATE ON live_streaming_boundary
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_streaming_boundary_no_delete",
        """
        CREATE TRIGGER live_streaming_boundary_no_delete
        BEFORE DELETE ON live_streaming_boundary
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


def _boundary_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    relays = _bool_bit(accepted, "relays_cross_node")
    cadence = accepted.get("cadence")
    if type(cadence) is not str or cadence != _CADENCE:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if relays is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 0, _CADENCE, 1)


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


def store_streaming_boundary(
    conn: sqlite3.Connection,
    *,
    local_stream: object,
    cross_node_relay: object = False,
    embedded_in_protocol: object = False,
    node_owns_cadence: object = False,
    multiplex_required: object = False,
    pipes: object = 1,
    auth_contexts: object = 1,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_streaming_boundary(
        local_stream=local_stream,
        cross_node_relay=cross_node_relay,
        embedded_in_protocol=embedded_in_protocol,
        node_owns_cadence=node_owns_cadence,
        multiplex_required=multiplex_required,
        pipes=pipes,
        auth_contexts=auth_contexts,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _boundary_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
