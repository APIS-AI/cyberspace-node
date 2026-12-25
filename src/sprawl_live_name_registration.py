"""Store one live name-registration claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_name_registration accepts it.
This module does not copy those rules.
The row records the kind, the folded key, the display, that the name is
not proof, that the row is readable, that the name is not registered,
and whether the claim is a rename.
The check returns the display, the key, the registered bit, and the
rename bit, so those stay on the row.
The authority flag stays off the row.
The catalog flag stays off the row.
The already-taken flag stays off the row.
The filter flag stays off the row.
The client-authority flag stays off the row.
Uniqueness is the canonical name.
Case variants share one key.
The first display and the first rename bit for that key stay.
The same claim does not write again.
A different display for that key is history_rewrite and leaves the row.
A different rename bit for that key is history_rewrite and leaves the
row.
A key that is not that display in lower case is history_rewrite.
A display that is not two ASCII letter words is history_rewrite.
A registered bit that is not false is history_rewrite.
A different registered bit, name-is-proof bit, or readable bit on that
row is history_rewrite and leaves the row.
A kind that is not a name registration returns without a write.
A display that is missing, empty, or not a string is history_rewrite.
A key that is missing, empty, or not a string is history_rewrite.
A name-is-proof bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A registered bit that is missing or not a bool is history_rewrite.
A rename bit that is missing or not a bool is history_rewrite.
A result that claims authority is history_rewrite.
A result that carries a catalog bit is history_rewrite.
A result that says the name is already taken is history_rewrite.
A result that says a filter is enforced is history_rewrite.
A result that says the client filter is authoritative is
history_rewrite.
A false closed flag is dropped from the returned claim.
Any other note is dropped from the returned claim.
A bad shape, a reserved name, a missing surname, a duplicate, a
deferred filter, a client authority, a dishonest flag, and a hold of
SOL stay off the row.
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

from sprawl_name_registration import (
    ObservationError,
    check_name_registration,
)

_TABLE = "live_name_registration"
_KIND = "name_registration"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "authority",
    "surname_in_catalog",
    "already_taken",
    "filter_enforced",
    "client_filter_authoritative",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_name_registration (
    kind TEXT NOT NULL,
    canonical_name_key TEXT NOT NULL,
    canonical_name_display TEXT NOT NULL,
    name_is_proof INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    registered INTEGER NOT NULL,
    is_rename INTEGER NOT NULL,
    PRIMARY KEY (kind, canonical_name_key)
)
"""

_INSERT = """
INSERT INTO live_name_registration (
    kind, canonical_name_key, canonical_name_display,
    name_is_proof, readable, registered, is_rename
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, canonical_name_key, canonical_name_display,
    name_is_proof, readable, registered, is_rename
FROM live_name_registration
WHERE kind = ? AND canonical_name_key = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_name_registration table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_name_registration_no_update",
        """
        CREATE TRIGGER live_name_registration_no_update
        BEFORE UPDATE ON live_name_registration
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_name_registration_no_delete",
        """
        CREATE TRIGGER live_name_registration_no_delete
        BEFORE DELETE ON live_name_registration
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


_PUBLIC = (
    "kind",
    "readable",
    "stored",
    "registered",
    "name_is_proof",
    "canonical_name_display",
    "canonical_name_key",
    "is_rename",
)


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _public(accepted: dict[str, object]) -> dict[str, object]:
    return {name: accepted[name] for name in _PUBLIC}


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


def _two_words(display: str) -> None:
    parts = display.split(" ")
    if len(parts) != 2:
        raise ObservationError("history_rewrite")
    for part in parts:
        if part == "" or not part.isascii() or not part.isalpha():
            raise ObservationError("history_rewrite")


def _claim_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    display = _text(accepted, "canonical_name_display")
    folded = _text(accepted, "canonical_name_key")
    name_is_proof = _bool_bit(accepted, "name_is_proof")
    readable = _bool_bit(accepted, "readable")
    registered = _bool_bit(accepted, "registered")
    is_rename = _bool_bit(accepted, "is_rename")
    _two_words(display)
    if folded != display.lower():
        raise ObservationError("history_rewrite")
    if name_is_proof is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    if registered is not False:
        raise ObservationError("history_rewrite")
    return (kind, folded, display, 0, 1, 0, 1 if is_rename else 0)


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


def store_name_registration(
    conn: sqlite3.Connection,
    *,
    display: object,
    authority: object = False,
    surname_in_catalog: object = True,
    already_taken: object = False,
    is_rename: object = False,
    filter_enforced: object = False,
    client_filter_authoritative: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_name_registration(
        display=display,
        authority=authority,
        surname_in_catalog=surname_in_catalog,
        already_taken=already_taken,
        is_rename=is_rename,
        filter_enforced=filter_enforced,
        client_filter_authoritative=client_filter_authoritative,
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
            return _public(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _public(accepted)
