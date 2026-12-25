"""Store one live surname-overlay claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_surname_overlay accepts it.
This module does not copy those rules.
The row records the kind, the folded key, the display, the presented
name, the uniqueness anchor, that the name is not proof, and that the
row is readable.
The check returns the display, the key, the presented name, and the
anchor, so those stay on the row.
The separate first, last, and overlay stay off the row.
The replaces-canonical flag stays off the row.
Uniqueness is the canonical name.
Case variants share one key.
The first display and the first presented name for that key stay.
The same claim does not write again.
A different display for that key is history_rewrite and leaves the row.
A different presented name for that key is history_rewrite and leaves
the row.
A key that is not that display in lower case is history_rewrite.
A presented name that is not that display followed by one word is
history_rewrite.
An anchor that is not canonical is history_rewrite.
A kind that is not a surname overlay returns without a write.
A display that is missing, empty, or not a string is history_rewrite.
A key that is missing, empty, or not a string is history_rewrite.
A presented name that is missing, empty, or not a string is
history_rewrite.
An anchor that is missing, empty, or not a string is history_rewrite.
A name-is-proof bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that replaces the canonical name is history_rewrite.
A bad shape, a replacement of the canonical name, a dishonest flag, and
a hold of SOL stay off the row.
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

from sprawl_surname_overlay import (
    ObservationError,
    check_surname_overlay,
)

_TABLE = "live_surname_overlay"
_KIND = "surname_overlay"
_ANCHOR = "canonical"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "replaces_canonical",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_surname_overlay (
    kind TEXT NOT NULL,
    canonical_name_key TEXT NOT NULL,
    canonical_name_display TEXT NOT NULL,
    presented TEXT NOT NULL,
    uniqueness_anchor TEXT NOT NULL,
    name_is_proof INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, canonical_name_key)
)
"""

_INSERT = """
INSERT INTO live_surname_overlay (
    kind, canonical_name_key, canonical_name_display, presented,
    uniqueness_anchor, name_is_proof, readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, canonical_name_key, canonical_name_display, presented,
    uniqueness_anchor, name_is_proof, readable
FROM live_surname_overlay
WHERE kind = ? AND canonical_name_key = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_surname_overlay table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_surname_overlay_no_update",
        """
        CREATE TRIGGER live_surname_overlay_no_update
        BEFORE UPDATE ON live_surname_overlay
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_surname_overlay_no_delete",
        """
        CREATE TRIGGER live_surname_overlay_no_delete
        BEFORE DELETE ON live_surname_overlay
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


def _claim_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    display = _text(accepted, "canonical_name_display")
    folded = _text(accepted, "canonical_name_key")
    presented = _text(accepted, "presented")
    anchor = _text(accepted, "uniqueness_anchor")
    name_is_proof = _bool_bit(accepted, "name_is_proof")
    readable = _bool_bit(accepted, "readable")
    if folded != display.lower():
        raise ObservationError("history_rewrite")
    prefix = display + " "
    if not presented.startswith(prefix):
        raise ObservationError("history_rewrite")
    word = presented[len(prefix):]
    if word == "" or " " in word:
        raise ObservationError("history_rewrite")
    if anchor != _ANCHOR:
        raise ObservationError("history_rewrite")
    if name_is_proof is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, folded, display, presented, anchor, 0, 1)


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


def store_surname_overlay(
    conn: sqlite3.Connection,
    *,
    first: object,
    last: object,
    overlay: object,
    replaces_canonical: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_surname_overlay(
        first=first,
        last=last,
        overlay=overlay,
        replaces_canonical=replaces_canonical,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _claim_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
