"""Store one live storage-split claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_storage_split accepts it.
This module does not copy those rules.
Canonical registry state and runtime state are separate SQLite databases.
Filesystem state is logs, an archived transcript, an artifact file, or a
payload directory.
The row records the kind, the filesystem kind, that the databases are
separate, that a SOL payment does not write commerce, and that the row
is readable.
The canonical backend and the runtime backend stay off the row.
The check does not return them.
The same filesystem kind does not write again.
A different filesystem kind is its own row.
A different separate bit, SOL-writes-commerce bit, or readable bit on
that row is history_rewrite and leaves the row.
A kind that is not storage split returns without a write.
A filesystem kind that is missing, empty, or not one of the four is
history_rewrite.
A separate bit that is not true is history_rewrite.
A SOL-writes-commerce bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A shared database, a bad backend, a bad filesystem, a retired ledger
write, a direct-message body, a private key, a dishonest flag, and a
hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not create a database and it does not write a file.
It does not open a socket.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_storage_split import (
    ObservationError,
    check_storage_split,
)

_TABLE = "live_storage_split"
_KIND = "storage_split"
_FILESYSTEM = frozenset(
    {
        "logs",
        "archived_transcript",
        "artifact_file",
        "payload_dir",
    }
)
_QUIET = (
    "stored",
    "readable",
    "separate",
    "sol_writes_commerce",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_storage_split (
    kind TEXT NOT NULL,
    filesystem_kind TEXT NOT NULL,
    separate INTEGER NOT NULL,
    sol_writes_commerce INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, filesystem_kind)
)
"""

_INSERT = """
INSERT INTO live_storage_split (
    kind, filesystem_kind, separate, sol_writes_commerce, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, filesystem_kind, separate, sol_writes_commerce, readable
FROM live_storage_split
WHERE kind = ? AND filesystem_kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_storage_split table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_storage_split_no_update",
        """
        CREATE TRIGGER live_storage_split_no_update
        BEFORE UPDATE ON live_storage_split
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_storage_split_no_delete",
        """
        CREATE TRIGGER live_storage_split_no_delete
        BEFORE DELETE ON live_storage_split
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


def _storage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    filesystem_kind = _text(accepted, "filesystem_kind")
    if filesystem_kind not in _FILESYSTEM:
        raise ObservationError("history_rewrite")
    separate = _bool_bit(accepted, "separate")
    sol_writes_commerce = _bool_bit(accepted, "sol_writes_commerce")
    readable = _bool_bit(accepted, "readable")
    if separate is not True:
        raise ObservationError("history_rewrite")
    if sol_writes_commerce is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, filesystem_kind, 1, 0, 1)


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


def store_storage_split(
    conn: sqlite3.Connection,
    *,
    canonical_backend: object,
    runtime_backend: object,
    filesystem_kind: object,
    same_database: object = False,
    writes_commerce_for_sol: object = False,
    stores_dm_body: object = False,
    stores_private_key: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same filesystem kind does not write again."""
    accepted = check_storage_split(
        canonical_backend=canonical_backend,
        runtime_backend=runtime_backend,
        filesystem_kind=filesystem_kind,
        same_database=same_database,
        writes_commerce_for_sol=writes_commerce_for_sol,
        stores_dm_body=stores_dm_body,
        stores_private_key=stores_private_key,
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
