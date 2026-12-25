"""Store one live surname-catalog claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_surname_catalog_entry accepts it.
This module does not copy those rules.
The row records the kind, the surname id, that the row is readable,
whether the surname is available for a new registration, that the
surname is not a balance, and whether an existing claim stays.
The check returns the surname id, the available bit, the balance bit,
and the existing-claim bit, so those stay on the row.
The display, the folded key, the availability mode, and the issued
identity stay off the row.
The new-registration flag stays off the row.
Uniqueness is the surname id.
The first available bit and the first existing-claim bit for that
surname stay.
The same claim does not write again.
A later display, key, or availability mode that keeps those bits does
not write again.
A later issued identity that keeps the existing-claim bit does not
write again.
A different available bit or a different existing-claim bit for that
surname is history_rewrite and leaves the row.
A different balance bit or a different readable bit on that row is
history_rewrite and leaves the row.
A kind that is not a surname catalog entry returns without a write.
A surname id that is missing, empty, or not a string is
history_rewrite.
An available bit that is missing or not a bool is history_rewrite.
An existing-claim bit that is missing or not a bool is history_rewrite.
A balance bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that claims a new registration is history_rewrite.
A bad surname, a bad display, a bad key, a bad availability, a bad
issued identity, a new registration that is not public, a dishonest
flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not register a surname.
It does not read, write, or generate a private key.
A surname is not a balance.
"""

from __future__ import annotations

import sqlite3

from sprawl_surname_catalog_entry import (
    ObservationError,
    check_surname_catalog_entry,
)

_TABLE = "live_surname_catalog_entry"
_KIND = "surname_catalog_entry"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "claims_new_registration",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_surname_catalog_entry (
    kind TEXT NOT NULL,
    surname_id TEXT NOT NULL,
    readable INTEGER NOT NULL,
    available_for_new INTEGER NOT NULL,
    is_balance INTEGER NOT NULL,
    existing_claim_stays INTEGER NOT NULL,
    PRIMARY KEY (kind, surname_id)
)
"""

_INSERT = """
INSERT INTO live_surname_catalog_entry (
    kind, surname_id, readable, available_for_new, is_balance,
    existing_claim_stays
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, surname_id, readable, available_for_new, is_balance,
    existing_claim_stays
FROM live_surname_catalog_entry
WHERE kind = ? AND surname_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_surname_catalog_entry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_surname_catalog_entry_no_update",
        """
        CREATE TRIGGER live_surname_catalog_entry_no_update
        BEFORE UPDATE ON live_surname_catalog_entry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_surname_catalog_entry_no_delete",
        """
        CREATE TRIGGER live_surname_catalog_entry_no_delete
        BEFORE DELETE ON live_surname_catalog_entry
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


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _claim_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    surname_id = accepted.get("surname_id")
    if type(surname_id) is not str or surname_id == "":
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    available = _bool_bit(accepted, "available_for_new")
    is_balance = _bool_bit(accepted, "is_balance")
    existing = _bool_bit(accepted, "existing_claim_stays")
    if readable is not True:
        raise ObservationError("history_rewrite")
    if is_balance is not False:
        raise ObservationError("history_rewrite")
    return (kind, surname_id, 1, 1 if available else 0, 0, 1 if existing else 0)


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


def store_surname_catalog_entry(
    conn: sqlite3.Connection,
    *,
    surname_id: object,
    surname_display: object,
    surname_key: object,
    availability_mode: object,
    issued_to_identity_id: object = None,
    claims_new_registration: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_surname_catalog_entry(
        surname_id=surname_id,
        surname_display=surname_display,
        surname_key=surname_key,
        availability_mode=availability_mode,
        issued_to_identity_id=issued_to_identity_id,
        claims_new_registration=claims_new_registration,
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
