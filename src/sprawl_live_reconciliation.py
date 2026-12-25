"""Store one live reconciliation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A reconciliation is written only after check_reconciliation accepts it.
This module does not copy those rules.
The row records the outcome.
The same outcome does not write again.
A different outcome keeps its own row.
A different readable bit or authoritative-kept bit on that row
is history_rewrite and leaves the row.
The subject stays off the row. The check requires it and does not
return it. Merged, corrected, revision, alarm, rolled back, surfaced,
and auditable stay off too. The check returns those with the outcome.
Authoritative state wins. A ghost kept over a hard fact is refused.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not publish the reconciliation.
"""

from __future__ import annotations

import sqlite3

from sprawl_ghost_reconcile import ObservationError, check_reconciliation

_TABLE = "live_reconciliation"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "authoritative_kept",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_reconciliation (
    outcome TEXT NOT NULL PRIMARY KEY,
    readable INTEGER NOT NULL,
    authoritative_kept INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_reconciliation (
    outcome, readable, authoritative_kept
) VALUES (?, ?, ?)
"""

_READ = """
SELECT outcome, readable, authoritative_kept
FROM live_reconciliation
WHERE outcome = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_reconciliation table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_reconciliation_no_update",
        """
        CREATE TRIGGER live_reconciliation_no_update
        BEFORE UPDATE ON live_reconciliation
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_reconciliation_no_delete",
        """
        CREATE TRIGGER live_reconciliation_no_delete
        BEFORE DELETE ON live_reconciliation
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


def _reconcile_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    outcome = accepted.get("outcome")
    readable = accepted.get("readable")
    authoritative_kept = accepted.get("authoritative_kept")
    if type(outcome) is not str or outcome == "":
        return None
    if type(readable) is not bool or type(authoritative_kept) is not bool:
        return None
    return (
        outcome,
        1 if readable else 0,
        1 if authoritative_kept else 0,
    )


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


def store_reconciliation(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    outcome: object,
    ghost_kept_over_hard: object = False,
    merged: object = False,
    corrected: object = False,
    revision: object = False,
    alarm: object = False,
    rolled_back: object = False,
    surfaced: object = False,
    auditable: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one outcome. The same outcome does not write again."""
    accepted = check_reconciliation(
        subject_id=subject_id,
        outcome=outcome,
        ghost_kept_over_hard=ghost_kept_over_hard,
        merged=merged,
        corrected=corrected,
        revision=revision,
        alarm=alarm,
        rolled_back=rolled_back,
        surfaced=surfaced,
        auditable=auditable,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "reconciliation" or not _quiet(accepted):
        return accepted
    key = _reconcile_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["authoritative_kept"] is not True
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
