"""Store one live relay session after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A relay session is written only after check_relay_session accepts it.
This module does not copy those rules.
The row records the session id, the client mode, the relay id, and the
destination node id.
Direct, a single hop, and a blind single hop are the modes.
The destination url, the status, the lease timestamps, and the identity
stay off the row.
The same session id and client mode do not write again.
A different session id keeps its own row.
A different client mode keeps its own row.
A different relay id, destination, or readable bit on that row is
history_rewrite and leaves the row.
A mode outside direct, single_hop, and blind_single_hop is history_rewrite
and leaves the row.
A missing field, a bad mode, a blind hop that shows an identity, and a
hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not open a session.
"""

from __future__ import annotations

import sqlite3

from sprawl_relay_session import ObservationError, check_relay_session

_TABLE = "live_relay_session"
_MODES = frozenset({"direct", "single_hop", "blind_single_hop"})
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_relay_session (
    relay_session_id TEXT NOT NULL,
    client_mode TEXT NOT NULL,
    relay_id TEXT NOT NULL,
    destination_node_id TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (relay_session_id, client_mode)
)
"""

_INSERT = """
INSERT INTO live_relay_session (
    relay_session_id, client_mode, relay_id, destination_node_id, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT relay_session_id, client_mode, relay_id, destination_node_id, readable
FROM live_relay_session
WHERE relay_session_id = ? AND client_mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_relay_session table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_relay_session_no_update",
        """
        CREATE TRIGGER live_relay_session_no_update
        BEFORE UPDATE ON live_relay_session
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_relay_session_no_delete",
        """
        CREATE TRIGGER live_relay_session_no_delete
        BEFORE DELETE ON live_relay_session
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


def _text(accepted: dict[str, object], name: str) -> str:
    value = accepted.get(name)
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _session_key(accepted: dict[str, object]) -> tuple[object, ...]:
    session_id = _text(accepted, "relay_session_id")
    mode = _text(accepted, "client_mode")
    if mode not in _MODES:
        raise ObservationError("history_rewrite")
    relay_id = _text(accepted, "relay_id")
    destination = _text(accepted, "destination_node_id")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (session_id, mode, relay_id, destination, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_relay_session(
    conn: sqlite3.Connection,
    *,
    relay_session_id: object,
    relay_id: object,
    destination_node_id: object,
    destination_node_url: object,
    client_mode: object,
    status: object,
    lease_started_at: object,
    lease_expires_at: object,
    last_activity_at: object,
    identity_id: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one relay session. The same session and mode do not write again."""
    accepted = check_relay_session(
        relay_session_id=relay_session_id,
        relay_id=relay_id,
        destination_node_id=destination_node_id,
        destination_node_url=destination_node_url,
        client_mode=client_mode,
        status=status,
        lease_started_at=lease_started_at,
        lease_expires_at=lease_expires_at,
        last_activity_at=last_activity_at,
        identity_id=identity_id,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "relay_session" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _session_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
