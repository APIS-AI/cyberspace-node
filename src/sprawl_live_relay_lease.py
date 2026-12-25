"""Store one live relay lease after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A lease is written only after check_relay_lease accepts it.
This module does not copy those rules.
The row records the session, the relay, the action, and that the lease
is bounded.
The start, the current time, and the expiry stay off the row.
open, renew, replace, and close each keep a row.
The same session, relay, and action do not write again.
A different session keeps its own row.
A different relay keeps its own row.
A different action keeps its own row.
A different bounded bit or readable bit on that row is history_rewrite
and leaves the row.
An action outside those four is history_rewrite and leaves the row.
A bounded bit that is not true is history_rewrite.
A readable bit that is not true is history_rewrite.
A missing field, a bad action, an unbounded lease, a lease that has not
started, an expired lease, per-packet rotation, constant rotation, and a
hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not assign a relay.
"""

from __future__ import annotations

import sqlite3

from sprawl_relay_lease import ObservationError, check_relay_lease

_TABLE = "live_relay_lease"
_ACTIONS = frozenset({"open", "renew", "replace", "close"})
_QUIET = (
    "stored",
    "readable",
    "bounded",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_relay_lease (
    relay_session_id TEXT NOT NULL,
    relay_id TEXT NOT NULL,
    action TEXT NOT NULL,
    bounded INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (relay_session_id, relay_id, action)
)
"""

_INSERT = """
INSERT INTO live_relay_lease (
    relay_session_id, relay_id, action, bounded, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT relay_session_id, relay_id, action, bounded, readable
FROM live_relay_lease
WHERE relay_session_id = ? AND relay_id = ? AND action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_relay_lease table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_relay_lease_no_update",
        """
        CREATE TRIGGER live_relay_lease_no_update
        BEFORE UPDATE ON live_relay_lease
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_relay_lease_no_delete",
        """
        CREATE TRIGGER live_relay_lease_no_delete
        BEFORE DELETE ON live_relay_lease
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


def _lease_key(accepted: dict[str, object]) -> tuple[object, ...]:
    session_id = _text(accepted, "relay_session_id")
    relay_id = _text(accepted, "relay_id")
    action = _text(accepted, "action")
    if action not in _ACTIONS:
        raise ObservationError("history_rewrite")
    bounded = _bool_bit(accepted, "bounded")
    readable = _bool_bit(accepted, "readable")
    if bounded is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (session_id, relay_id, action, 1, 1)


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


def store_relay_lease(
    conn: sqlite3.Connection,
    *,
    relay_session_id: object,
    relay_id: object,
    action: object,
    lease_started_at: object,
    now_at: object,
    lease_expires_at: object = None,
    per_packet: object = False,
    constant_rotation: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one lease. The same session, relay, and action do not write again."""
    accepted = check_relay_lease(
        relay_session_id=relay_session_id,
        relay_id=relay_id,
        action=action,
        lease_started_at=lease_started_at,
        now_at=now_at,
        lease_expires_at=lease_expires_at,
        per_packet=per_packet,
        constant_rotation=constant_rotation,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "relay_lease" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _lease_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
