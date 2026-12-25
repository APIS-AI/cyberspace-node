"""Store one live authoritative fact after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A fact is written only after check_authoritative_state accepts it.
This module does not copy those rules.
The row records the fact kind, the subject, and whether the fact is delayed.
A delayed fact and a prompt fact each keep their own row.
The same kind, subject, and delay do not write again.
A different readable bit, authoritative bit, or ghost bit on that same row
is history_rewrite and leaves the row.
Committed, integrity, and replay stay off the row.
The check requires them and does not return them.
A balance fact is refused.
A ghost is not that fact.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not publish the fact.
"""

from __future__ import annotations

import sqlite3

from sprawl_authoritative_state import ObservationError, check_authoritative_state

_TABLE = "live_authoritative_state"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "authoritative",
    "ghost",
    "delayed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_authoritative_state (
    fact_kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    delayed INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    authoritative INTEGER NOT NULL,
    ghost INTEGER NOT NULL,
    PRIMARY KEY (fact_kind, subject_id, delayed)
)
"""

_INSERT = """
INSERT INTO live_authoritative_state (
    fact_kind, subject_id, delayed, readable, authoritative, ghost
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT fact_kind, subject_id, delayed, readable, authoritative, ghost
FROM live_authoritative_state
WHERE fact_kind = ? AND subject_id = ? AND delayed = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_authoritative_state table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_authoritative_state_no_update",
        """
        CREATE TRIGGER live_authoritative_state_no_update
        BEFORE UPDATE ON live_authoritative_state
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_authoritative_state_no_delete",
        """
        CREATE TRIGGER live_authoritative_state_no_delete
        BEFORE DELETE ON live_authoritative_state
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


def _fact_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    fact_kind = accepted.get("fact_kind")
    subject_id = accepted.get("subject_id")
    delayed = accepted.get("delayed")
    readable = accepted.get("readable")
    authoritative = accepted.get("authoritative")
    ghost = accepted.get("ghost")
    if type(fact_kind) is not str or fact_kind == "":
        return None
    if type(subject_id) is not str or subject_id == "":
        return None
    if (
        type(delayed) is not bool
        or type(readable) is not bool
        or type(authoritative) is not bool
        or type(ghost) is not bool
    ):
        return None
    return (
        fact_kind,
        subject_id,
        1 if delayed else 0,
        1 if readable else 0,
        1 if authoritative else 0,
        1 if ghost else 0,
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


def store_authoritative_state(
    conn: sqlite3.Connection,
    *,
    fact_kind: object,
    subject_id: object,
    committed: object,
    integrity_protected: object,
    replay_safe: object,
    delayed: object = False,
    ghost: object = False,
    rewrites_hard: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one fact. The same kind, subject, and delay do not write again."""
    accepted = check_authoritative_state(
        fact_kind=fact_kind,
        subject_id=subject_id,
        committed=committed,
        integrity_protected=integrity_protected,
        replay_safe=replay_safe,
        delayed=delayed,
        ghost=ghost,
        rewrites_hard=rewrites_hard,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "authoritative_state" or not _quiet(accepted):
        return accepted
    key = _fact_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["authoritative"] is not True
        or accepted["ghost"] is not False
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
