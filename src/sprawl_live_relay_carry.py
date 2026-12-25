"""Store one live relay carry after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A carry is written only after check_relay_carry accepts it.
This module does not copy those rules.
The row records that the relay carries the envelope and does not
interpret a renderer.
The same reading does not write again.
A different readable bit on that row is history_rewrite and leaves the row.
A ghost treated as canonical stays off the row.
The check refuses it and does not return it.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not interpret a renderer.
"""

from __future__ import annotations

import sqlite3

from sprawl_ghost_boundary import ObservationError, check_relay_carry

_TABLE = "live_relay_carry"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "carries_envelope",
    "understands_renderer",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_relay_carry (
    carries_envelope INTEGER NOT NULL,
    understands_renderer INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (carries_envelope, understands_renderer)
)
"""

_INSERT = """
INSERT INTO live_relay_carry (
    carries_envelope, understands_renderer, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT carries_envelope, understands_renderer, readable
FROM live_relay_carry
WHERE carries_envelope = ? AND understands_renderer = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_relay_carry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_relay_carry_no_update",
        """
        CREATE TRIGGER live_relay_carry_no_update
        BEFORE UPDATE ON live_relay_carry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_relay_carry_no_delete",
        """
        CREATE TRIGGER live_relay_carry_no_delete
        BEFORE DELETE ON live_relay_carry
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


def _carry_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    carries_envelope = accepted.get("carries_envelope")
    understands_renderer = accepted.get("understands_renderer")
    readable = accepted.get("readable")
    if (
        type(carries_envelope) is not bool
        or type(understands_renderer) is not bool
        or type(readable) is not bool
    ):
        return None
    return (
        1 if carries_envelope else 0,
        1 if understands_renderer else 0,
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


def store_relay_carry(
    conn: sqlite3.Connection,
    *,
    carries_envelope: object,
    understands_renderer: object = False,
    predicted_as_canonical: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one carry. The same reading does not write again."""
    accepted = check_relay_carry(
        carries_envelope=carries_envelope,
        understands_renderer=understands_renderer,
        predicted_as_canonical=predicted_as_canonical,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "relay_carry" or not _quiet(accepted):
        return accepted
    key = _carry_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["carries_envelope"] is not True
        or accepted["understands_renderer"] is not False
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
