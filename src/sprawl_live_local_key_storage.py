"""Store one live local key-storage claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_local_key_storage accepts it.
This module does not copy those rules.
The row records the mode, whether storage is encrypted, that no file
was written, and that encrypted storage is preferred.
The filename and the location stay off the row.
The same mode and encrypted bit do not write again.
A different mode keeps its own row.
A different encrypted bit keeps its own row.
A different written bit, preferred bit, or readable bit on that row is
history_rewrite and leaves the row.
A written bit that is not false is history_rewrite.
A preferred bit that is not true is history_rewrite.
A readable bit that is not true is history_rewrite.
A mode that is not an integer is history_rewrite.
A place that is not local, a bad mode, a world-readable mode, a
group-readable mode, a bad filename, a filename of key.txt, a file
deleted on unlink, a registry that can restore the key, a bad encrypted
flag, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not write a key file.
It does not read or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_local_key_storage import ObservationError, check_local_key_storage

_TABLE = "live_local_key_storage"
_QUIET = (
    "stored",
    "readable",
    "file_written",
    "prefers_encrypted",
    "encrypted",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_local_key_storage (
    mode INTEGER NOT NULL,
    encrypted INTEGER NOT NULL,
    file_written INTEGER NOT NULL,
    prefers_encrypted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (mode, encrypted)
)
"""

_INSERT = """
INSERT INTO live_local_key_storage (
    mode, encrypted, file_written, prefers_encrypted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT mode, encrypted, file_written, prefers_encrypted, readable
FROM live_local_key_storage
WHERE mode = ? AND encrypted = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_local_key_storage table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_local_key_storage_no_update",
        """
        CREATE TRIGGER live_local_key_storage_no_update
        BEFORE UPDATE ON live_local_key_storage
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_local_key_storage_no_delete",
        """
        CREATE TRIGGER live_local_key_storage_no_delete
        BEFORE DELETE ON live_local_key_storage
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
    mode = accepted.get("mode")
    if type(mode) is not int:
        raise ObservationError("history_rewrite")
    encrypted = _bool_bit(accepted, "encrypted")
    file_written = _bool_bit(accepted, "file_written")
    prefers_encrypted = _bool_bit(accepted, "prefers_encrypted")
    readable = _bool_bit(accepted, "readable")
    if file_written is not False:
        raise ObservationError("history_rewrite")
    if prefers_encrypted is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (mode, 1 if encrypted else 0, 0, 1, 1)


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


def store_local_key_storage(
    conn: sqlite3.Connection,
    *,
    location: object,
    mode: object,
    filename: object,
    encrypted: object = False,
    unlinked_wallet_deletes_file: object = False,
    registry_can_restore: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same mode and encrypted bit do not write again."""
    accepted = check_local_key_storage(
        location=location,
        mode=mode,
        filename=filename,
        encrypted=encrypted,
        unlinked_wallet_deletes_file=unlinked_wallet_deletes_file,
        registry_can_restore=registry_can_restore,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "local_key_storage" or not _quiet(accepted):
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
