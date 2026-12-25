"""Store one live soft telemetry classification after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A classification is written only after check_soft_telemetry accepts it.
This module does not copy those rules.
The row records the confidence.
An int and a float stay distinct, so the confidence is text.
The same confidence does not write again.
A different confidence keeps its own row.
A different authoritative bit or ghost bit on that row
is history_rewrite and leaves the row.
The channel and the semantic stay off the row.
The check requires them and does not return them.
Soft telemetry marked authoritative is refused.
A classification that is not a ghost is refused.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not publish the reading.
"""

from __future__ import annotations

import sqlite3

from sprawl_telemetry_class import ObservationError, check_soft_telemetry

_TABLE = "live_soft_telemetry"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "authoritative",
    "ghost",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_soft_telemetry (
    confidence_kind TEXT NOT NULL,
    confidence_text TEXT NOT NULL,
    authoritative INTEGER NOT NULL,
    ghost INTEGER NOT NULL,
    PRIMARY KEY (confidence_kind, confidence_text)
)
"""

_INSERT = """
INSERT INTO live_soft_telemetry (
    confidence_kind, confidence_text, authoritative, ghost
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT confidence_kind, confidence_text, authoritative, ghost
FROM live_soft_telemetry
WHERE confidence_kind = ? AND confidence_text = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_soft_telemetry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_soft_telemetry_no_update",
        """
        CREATE TRIGGER live_soft_telemetry_no_update
        BEFORE UPDATE ON live_soft_telemetry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_soft_telemetry_no_delete",
        """
        CREATE TRIGGER live_soft_telemetry_no_delete
        BEFORE DELETE ON live_soft_telemetry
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


def _soft_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    number = _number_key(accepted.get("confidence"))
    authoritative = accepted.get("authoritative")
    ghost = accepted.get("ghost")
    if number is None:
        return None
    if type(authoritative) is not bool or type(ghost) is not bool:
        return None
    kind, text = number
    return (
        kind,
        text,
        1 if authoritative else 0,
        1 if ghost else 0,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[:2]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_soft_telemetry(
    conn: sqlite3.Connection,
    *,
    channel: object,
    semantic: object,
    authoritative: object,
    ghost: object,
    confidence: object,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one classification. The same confidence does not write again."""
    accepted = check_soft_telemetry(
        channel=channel,
        semantic=semantic,
        authoritative=authoritative,
        ghost=ghost,
        confidence=confidence,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "soft_telemetry" or not _quiet(accepted):
        return accepted
    key = _soft_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["authoritative"] is not False
        or accepted["ghost"] is not True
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
