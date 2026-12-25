"""Store one live identity-storage-class claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_identity_storage_class accepts it.
This module does not copy those rules.
The row records the kind, the storage class, whether that class is local
only, and that the row is readable.
The caller's exposure flag, room-read flag, private-key flag, proof flag,
and the other declared fields stay off the row.
The check does not return them.
Canonical, profile, and private key are different rows.
The same class does not write again.
Private key is local only.
Canonical and profile are not.
A different local-only bit or readable bit on that row is history_rewrite
and leaves the row.
A kind that is not identity storage class returns without a write.
A storage class that is missing, empty, or not one of those three values
is history_rewrite.
A local-only bit that is missing, not a bool, or that does not match the
class is history_rewrite.
A readable bit that is not true is history_rewrite.
A bad class, private key material, an exposure, a room read, a use as
proof, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store a record of key material.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_identity_storage_class import (
    ObservationError,
    check_identity_storage_class,
)

_TABLE = "live_identity_storage_class"
_KIND = "identity_storage_class"
_ACCEPTED = frozenset({"canonical", "profile", "private_key"})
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
CREATE TABLE IF NOT EXISTS live_identity_storage_class (
    kind TEXT NOT NULL,
    storage_class TEXT NOT NULL,
    local_only INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, storage_class)
)
"""

_INSERT = """
INSERT INTO live_identity_storage_class (
    kind, storage_class, local_only, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, storage_class, local_only, readable
FROM live_identity_storage_class
WHERE kind = ? AND storage_class = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_identity_storage_class table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_identity_storage_class_no_update",
        """
        CREATE TRIGGER live_identity_storage_class_no_update
        BEFORE UPDATE ON live_identity_storage_class
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_identity_storage_class_no_delete",
        """
        CREATE TRIGGER live_identity_storage_class_no_delete
        BEFORE DELETE ON live_identity_storage_class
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


def _class_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    storage_class = _text(accepted, "storage_class")
    if storage_class not in _ACCEPTED:
        raise ObservationError("history_rewrite")
    local_only = _bool_bit(accepted, "local_only")
    readable = _bool_bit(accepted, "readable")
    if local_only is not (storage_class == "private_key"):
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, storage_class, 1 if local_only else 0, 1)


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


def store_identity_storage_class(
    conn: sqlite3.Connection,
    *,
    storage_class: object,
    exposed_through_room_api: object = False,
    required_for_room_read: object = False,
    includes_private_key: object = False,
    used_as_proof: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same storage class does not write again."""
    accepted = check_identity_storage_class(
        storage_class=storage_class,
        exposed_through_room_api=exposed_through_room_api,
        required_for_room_read=required_for_room_read,
        includes_private_key=includes_private_key,
        used_as_proof=used_as_proof,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _class_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
