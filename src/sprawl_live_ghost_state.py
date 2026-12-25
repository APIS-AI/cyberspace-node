"""Store one live ghost reading after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A reading is written only after check_ghost_state accepts it.
This module does not copy those rules.
The row records the confidence and the freshness.
An int and a float stay distinct, so the confidence is text.
The same confidence and freshness do not write again.
A different confidence or freshness keeps its own row.
A different readable bit, authoritative bit, yields bit, or local bit
on that same row is history_rewrite and leaves the row.
The subject stays off the row.
The check requires it and does not return it.
A ghost marked authoritative is refused.
A ghost signed as truth is refused.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not publish the reading.
"""

from __future__ import annotations

import sqlite3

from sprawl_ghost_state import ObservationError, check_ghost_state

_TABLE = "live_ghost_state"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "authoritative",
    "yields",
    "local",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_ghost_state (
    confidence_kind TEXT NOT NULL,
    confidence_text TEXT NOT NULL,
    freshness TEXT NOT NULL,
    readable INTEGER NOT NULL,
    authoritative INTEGER NOT NULL,
    yields INTEGER NOT NULL,
    local INTEGER NOT NULL,
    PRIMARY KEY (confidence_kind, confidence_text, freshness)
)
"""

_INSERT = """
INSERT INTO live_ghost_state (
    confidence_kind, confidence_text, freshness,
    readable, authoritative, yields, local
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT confidence_kind, confidence_text, freshness,
       readable, authoritative, yields, local
FROM live_ghost_state
WHERE confidence_kind = ? AND confidence_text = ? AND freshness = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_ghost_state table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_ghost_state_no_update",
        """
        CREATE TRIGGER live_ghost_state_no_update
        BEFORE UPDATE ON live_ghost_state
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_ghost_state_no_delete",
        """
        CREATE TRIGGER live_ghost_state_no_delete
        BEFORE DELETE ON live_ghost_state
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


def _number_key(value: object) -> tuple[str, str] | None:
    if type(value) is bool:
        return None
    if type(value) is int:
        return ("int", str(value))
    if type(value) is float:
        return ("float", repr(value))
    return None


def _ghost_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    number = _number_key(accepted.get("confidence"))
    freshness = accepted.get("freshness")
    readable = accepted.get("readable")
    authoritative = accepted.get("authoritative")
    yields = accepted.get("yields")
    local = accepted.get("local")
    if number is None:
        return None
    if type(freshness) is not str or freshness == "":
        return None
    if (
        type(readable) is not bool
        or type(authoritative) is not bool
        or type(yields) is not bool
        or type(local) is not bool
    ):
        return None
    kind, text = number
    return (
        kind,
        text,
        freshness,
        1 if readable else 0,
        1 if authoritative else 0,
        1 if yields else 0,
        1 if local else 0,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[:3]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_ghost_state(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    confidence: object,
    freshness: object,
    local: object,
    yields: object,
    marked_authoritative: object = False,
    signed_as_truth: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one reading. The same confidence and freshness do not write again."""
    accepted = check_ghost_state(
        subject_id=subject_id,
        confidence=confidence,
        freshness=freshness,
        local=local,
        yields=yields,
        marked_authoritative=marked_authoritative,
        signed_as_truth=signed_as_truth,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "ghost_state" or not _quiet(accepted):
        return accepted
    key = _ghost_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["authoritative"] is not False
        or accepted["yields"] is not True
        or accepted["local"] is not True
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
