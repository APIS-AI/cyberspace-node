"""Store one live ghost freshness reading after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A reading is written only after check_ghost_freshness accepts it.
This module does not copy those rules.
The row records the state and whether the channel is silent.
The same state and silence do not write again.
A different state or silence keeps its own row.
A different readable bit on that row is history_rewrite and leaves the row.
The channel, the confidence, and the clocks stay off the row.
The check requires them and does not return them.
Silence is not proof.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not publish the reading.
"""

from __future__ import annotations

import sqlite3

from sprawl_ghost_freshness import ObservationError, check_ghost_freshness

_TABLE = "live_ghost_freshness"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "silence",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_ghost_freshness (
    state TEXT NOT NULL,
    silence INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (state, silence)
)
"""

_INSERT = """
INSERT INTO live_ghost_freshness (
    state, silence, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT state, silence, readable
FROM live_ghost_freshness
WHERE state = ? AND silence = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_ghost_freshness table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_ghost_freshness_no_update",
        """
        CREATE TRIGGER live_ghost_freshness_no_update
        BEFORE UPDATE ON live_ghost_freshness
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_ghost_freshness_no_delete",
        """
        CREATE TRIGGER live_ghost_freshness_no_delete
        BEFORE DELETE ON live_ghost_freshness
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


def _freshness_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    state = accepted.get("state")
    silence = accepted.get("silence")
    readable = accepted.get("readable")
    if type(state) is not str or state == "":
        return None
    if type(silence) is not bool or type(readable) is not bool:
        return None
    return (
        state,
        1 if silence else 0,
        1 if readable else 0,
    )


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


def store_ghost_freshness(
    conn: sqlite3.Connection,
    *,
    channel: object,
    confidence: object,
    predicted_at: object,
    authoritative_base_at: object,
    stale_after: object,
    now: object,
    observed_state: object,
    predicted: object,
    fault_after: object = None,
    silence: object = False,
    treated_as_proof: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one reading. The same state and silence do not write again."""
    accepted = check_ghost_freshness(
        channel=channel,
        confidence=confidence,
        predicted_at=predicted_at,
        authoritative_base_at=authoritative_base_at,
        stale_after=stale_after,
        now=now,
        observed_state=observed_state,
        predicted=predicted,
        fault_after=fault_after,
        silence=silence,
        treated_as_proof=treated_as_proof,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "ghost_freshness" or not _quiet(accepted):
        return accepted
    key = _freshness_key(accepted)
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
