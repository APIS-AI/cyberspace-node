"""Store one live canonical-name claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_canonical_name accepts it.
This module does not copy those rules.
The row records the kind, the folded key, the display, that the name is
not proof, and that the row is readable.
The check returns the display and the key, so both stay on the row.
Case variants share one key.
The first display for that key stays.
The same display does not write again.
A different display for that key is history_rewrite and leaves the row.
A kind that is not a canonical name returns without a write.
A display that is missing, empty, or not a string is history_rewrite.
A key that is missing, empty, or not a string is history_rewrite.
A key that is not that display in lower case is history_rewrite.
A name-is-proof bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A bad shape, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not register a name.
It does not read, write, or generate a private key.
"""

from __future__ import annotations

import sqlite3

from sprawl_canonical_name import (
    ObservationError,
    check_canonical_name,
)

_TABLE = "live_canonical_name"
_KIND = "canonical_name"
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
CREATE TABLE IF NOT EXISTS live_canonical_name (
    kind TEXT NOT NULL,
    canonical_name_key TEXT NOT NULL,
    canonical_name_display TEXT NOT NULL,
    name_is_proof INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, canonical_name_key)
)
"""

_INSERT = """
INSERT INTO live_canonical_name (
    kind, canonical_name_key, canonical_name_display, name_is_proof, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, canonical_name_key, canonical_name_display, name_is_proof, readable
FROM live_canonical_name
WHERE kind = ? AND canonical_name_key = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_canonical_name table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_canonical_name_no_update",
        """
        CREATE TRIGGER live_canonical_name_no_update
        BEFORE UPDATE ON live_canonical_name
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_canonical_name_no_delete",
        """
        CREATE TRIGGER live_canonical_name_no_delete
        BEFORE DELETE ON live_canonical_name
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


def _name_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    display = _text(accepted, "canonical_name_display")
    folded = _text(accepted, "canonical_name_key")
    name_is_proof = _bool_bit(accepted, "name_is_proof")
    readable = _bool_bit(accepted, "readable")
    if folded != display.lower():
        raise ObservationError("history_rewrite")
    if name_is_proof is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, folded, display, 0, 1)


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


def store_canonical_name(
    conn: sqlite3.Connection,
    *,
    display: object,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same display does not write again."""
    accepted = check_canonical_name(
        display=display,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _name_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
