"""Store one live hard telemetry classification after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A classification is written only after check_hard_telemetry accepts it.
This module does not copy those rules.
The row records that the reading is readable, authoritative, and not a ghost.
The same classification does not write again.
A different readable bit, authoritative bit, or ghost bit on that row
is history_rewrite and leaves the row.
The channel and the semantic stay off the row.
The check requires them and does not return them.
A ghost marked as hard telemetry is refused.
A classification by transport is refused.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not publish the reading.
"""

from __future__ import annotations

import sqlite3

from sprawl_telemetry_class import ObservationError, check_hard_telemetry

_TABLE = "live_hard_telemetry"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "authoritative",
    "ghost",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_hard_telemetry (
    kind TEXT NOT NULL PRIMARY KEY,
    readable INTEGER NOT NULL,
    authoritative INTEGER NOT NULL,
    ghost INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_hard_telemetry (
    kind, readable, authoritative, ghost
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, readable, authoritative, ghost
FROM live_hard_telemetry
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_hard_telemetry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_hard_telemetry_no_update",
        """
        CREATE TRIGGER live_hard_telemetry_no_update
        BEFORE UPDATE ON live_hard_telemetry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_hard_telemetry_no_delete",
        """
        CREATE TRIGGER live_hard_telemetry_no_delete
        BEFORE DELETE ON live_hard_telemetry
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


def _hard_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    kind = accepted.get("kind")
    readable = accepted.get("readable")
    authoritative = accepted.get("authoritative")
    ghost = accepted.get("ghost")
    if type(kind) is not str or kind == "":
        return None
    if (
        type(readable) is not bool
        or type(authoritative) is not bool
        or type(ghost) is not bool
    ):
        return None
    return (
        kind,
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
    return conn.execute(_READ, (key[0],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_hard_telemetry(
    conn: sqlite3.Connection,
    *,
    channel: object,
    semantic: object,
    authoritative: object,
    ghost: object = False,
    transport_only: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one classification. The same classification does not write again."""
    accepted = check_hard_telemetry(
        channel=channel,
        semantic=semantic,
        authoritative=authoritative,
        ghost=ghost,
        transport_only=transport_only,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "hard_telemetry" or not _quiet(accepted):
        return accepted
    key = _hard_key(accepted)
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
