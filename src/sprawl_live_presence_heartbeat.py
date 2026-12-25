"""Store one live presence-heartbeat claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_presence_heartbeat accepts it.
This module does not copy those rules.
The row records the kind, the owner, that the heartbeat is not universal,
and that the row is readable.
The check returns the owner and the universal bit, so those stay on the row.
The participant-controls value, the universal-heartbeat flag, and the
raw-timing flag stay off the row.
Uniqueness is the owner.
The same owner does not write again.
An agent claim, a cli claim, and a human claim are different rows.
A repeated visibility control is the same row.
A different universal bit or readable bit for that owner is
history_rewrite and leaves the row.
A kind that is not a presence heartbeat returns without a write.
An owner that is missing, not a string, or not agent, cli, or human is
history_rewrite.
A universal bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names participant controls, a universal heartbeat, raw
timing, or a liveness owner is history_rewrite.
A bad owner, raw timing, a universal heartbeat, a dishonest flag, and a
hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not beat a heartbeat and it does not expose raw timing.
It does not store a private key.
It does not read, write, or generate a private key.
Liveness stays with the owner. The participant controls visibility.
"""

from __future__ import annotations

import sqlite3

from sprawl_presence_heartbeat import (
    ObservationError,
    check_presence_heartbeat,
)

_TABLE = "live_presence_heartbeat"
_KIND = "presence_heartbeat"
_OWNERS = ("agent", "cli", "human")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "participant_controls",
    "universal_heartbeat",
    "raw_timing",
    "liveness_owner",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_presence_heartbeat (
    kind TEXT NOT NULL,
    owner TEXT NOT NULL,
    universal INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, owner)
)
"""

_INSERT = """
INSERT INTO live_presence_heartbeat (
    kind, owner, universal, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, owner, universal, readable
FROM live_presence_heartbeat
WHERE kind = ? AND owner = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_presence_heartbeat table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_presence_heartbeat_no_update",
        """
        CREATE TRIGGER live_presence_heartbeat_no_update
        BEFORE UPDATE ON live_presence_heartbeat
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_presence_heartbeat_no_delete",
        """
        CREATE TRIGGER live_presence_heartbeat_no_delete
        BEFORE DELETE ON live_presence_heartbeat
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


def _heartbeat_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    owner = accepted.get("owner")
    if type(owner) is not str or owner not in _OWNERS:
        raise ObservationError("history_rewrite")
    universal = _bool_bit(accepted, "universal")
    readable = _bool_bit(accepted, "readable")
    if universal is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, owner, 0, 1)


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


def store_presence_heartbeat(
    conn: sqlite3.Connection,
    *,
    liveness_owner: object,
    participant_controls: object,
    universal_heartbeat: object = False,
    raw_timing: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same owner does not write again."""
    accepted = check_presence_heartbeat(
        liveness_owner=liveness_owner,
        participant_controls=participant_controls,
        universal_heartbeat=universal_heartbeat,
        raw_timing=raw_timing,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _heartbeat_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
