"""Store one live reserved-name claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_reserved_name accepts it.
This module does not copy those rules.
The row records the kind, whether the name is reserved, whether
authority assigned it, that the name is not proof, and that the row
is readable.
The check does not return the first or the last, so both stay off the row.
The authority flag stays off the row.
The check returns authority_assigned.
An ordinary name shares one row.
An authority-assigned reserved name shares one other row.
The same reservation does not write again.
A different name-is-proof bit or readable bit on that row is
history_rewrite and leaves the row.
Authority assigned without the reserved bit is history_rewrite.
A reserved bit without authority assigned is history_rewrite.
A kind that is not a reserved name returns without a write.
A reserved bit that is missing or not a bool is history_rewrite.
An authority-assigned bit that is missing or not a bool is
history_rewrite.
A name-is-proof bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A bad shape, a reserved name without authority, a dishonest flag, and a
hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not assign a name.
It does not read, write, or generate a private key.
"""

from __future__ import annotations

import sqlite3

from sprawl_reserved_name import (
    ObservationError,
    check_reserved_name,
)

_TABLE = "live_reserved_name"
_KIND = "reserved_name"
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
CREATE TABLE IF NOT EXISTS live_reserved_name (
    kind TEXT NOT NULL,
    reserved INTEGER NOT NULL,
    authority_assigned INTEGER NOT NULL,
    name_is_proof INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, reserved, authority_assigned)
)
"""

_INSERT = """
INSERT INTO live_reserved_name (
    kind, reserved, authority_assigned, name_is_proof, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, reserved, authority_assigned, name_is_proof, readable
FROM live_reserved_name
WHERE kind = ? AND reserved = ? AND authority_assigned = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_reserved_name table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_reserved_name_no_update",
        """
        CREATE TRIGGER live_reserved_name_no_update
        BEFORE UPDATE ON live_reserved_name
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_reserved_name_no_delete",
        """
        CREATE TRIGGER live_reserved_name_no_delete
        BEFORE DELETE ON live_reserved_name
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
    reserved = _bool_bit(accepted, "reserved")
    authority_assigned = _bool_bit(accepted, "authority_assigned")
    name_is_proof = _bool_bit(accepted, "name_is_proof")
    readable = _bool_bit(accepted, "readable")
    if name_is_proof is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    if authority_assigned is not reserved:
        raise ObservationError("history_rewrite")
    return (kind, int(reserved), int(authority_assigned), 0, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_reserved_name(
    conn: sqlite3.Connection,
    *,
    first: object,
    last: object,
    authority: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same reservation does not write again."""
    accepted = check_reserved_name(
        first=first,
        last=last,
        authority=authority,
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
