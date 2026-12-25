"""Store one live client-storage claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_client_storage accepts it.
This module does not copy those rules.
The row records the kind, that the storage is not authority, that it
stays separate, and that the row is readable.
The check returns the authority bit and the separate bit, so those stay
on the row.
The home, the record class, the protocol-authority flag, the
registry-internals flag, the room-authority flag, the private-key flag,
and the unbounded flag stay off the row.
There is one accepted row.
The same claim does not write again.
Another record class is the same row.
A different authority bit, separate bit, or readable bit on that row is
history_rewrite and leaves the row.
A kind that is not client storage returns without a write.
An authority bit that is missing, not a bool, or not false is
history_rewrite.
A separate bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a home, a record class, protocol authority,
registry internals, room authority, a private key, or an unbounded store
is history_rewrite.
A bad home, a bad class, protocol authority, registry internals, room
authority, a private key, an unbounded store, a dishonest flag, and a
hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store a client record and it does not store a private key.
It does not read, write, or generate a private key.
Client storage is separate. It is not protocol authority.
"""

from __future__ import annotations

import sqlite3

from sprawl_client_storage import (
    ObservationError,
    check_client_storage,
)

_TABLE = "live_client_storage"
_KIND = "client_storage"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "home",
    "record_class",
    "protocol_authority",
    "registry_internals",
    "room_authority",
    "includes_private_key",
    "unbounded",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_client_storage (
    kind TEXT NOT NULL,
    authority INTEGER NOT NULL,
    separate INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_client_storage (
    kind, authority, separate, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, authority, separate, readable
FROM live_client_storage
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_client_storage table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_client_storage_no_update",
        """
        CREATE TRIGGER live_client_storage_no_update
        BEFORE UPDATE ON live_client_storage
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_client_storage_no_delete",
        """
        CREATE TRIGGER live_client_storage_no_delete
        BEFORE DELETE ON live_client_storage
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


def _storage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    authority = _bool_bit(accepted, "authority")
    separate = _bool_bit(accepted, "separate")
    readable = _bool_bit(accepted, "readable")
    if authority is not False:
        raise ObservationError("history_rewrite")
    if separate is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 0, 1, 1)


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


def store_client_storage(
    conn: sqlite3.Connection,
    *,
    home: object,
    record_class: object,
    protocol_authority: object = False,
    registry_internals: object = False,
    room_authority: object = False,
    includes_private_key: object = False,
    unbounded: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_client_storage(
        home=home,
        record_class=record_class,
        protocol_authority=protocol_authority,
        registry_internals=registry_internals,
        room_authority=room_authority,
        includes_private_key=includes_private_key,
        unbounded=unbounded,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _storage_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
