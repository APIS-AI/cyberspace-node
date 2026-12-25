"""Store one live home-layout claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_home_layout accepts it.
This module does not copy those rules.
The row records the kind, the canonical registry database name, the
canonical runtime database name, the private key file name, the public
key file name, that the claim created nothing, and that the row is
readable.
The caller's sprawl_home stays off the row.
The check does not return it.
The same layout does not write again.
A different registry name, runtime name, key file name, created bit, or
readable bit on that row is history_rewrite and leaves the row.
A kind that is not home layout returns without a write.
A name that is missing, empty, or not the canonical relative name is
history_rewrite.
A created bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A missing directory, a bad home, a private key under the registry, a
created directory, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not create a directory and it does not write a file.
It does not open a socket.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_home_layout import (
    ObservationError,
    check_home_layout,
)

_TABLE = "live_home_layout"
_KIND = "home_layout"
_REGISTRY_DB = "registry/registry.sqlite"
_RUNTIME_DB = "runtime/runtime.sqlite"
_PRIVATE_KEY_NAME = "keys/node.key"
_PUBLIC_KEY_NAME = "keys/node.pub"
_QUIET = (
    "stored",
    "readable",
    "created",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_home_layout (
    kind TEXT NOT NULL,
    registry_db TEXT NOT NULL,
    runtime_db TEXT NOT NULL,
    private_key_name TEXT NOT NULL,
    public_key_name TEXT NOT NULL,
    created INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_home_layout (
    kind, registry_db, runtime_db, private_key_name, public_key_name,
    created, readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, registry_db, runtime_db, private_key_name, public_key_name,
    created, readable
FROM live_home_layout
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_home_layout table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_home_layout_no_update",
        """
        CREATE TRIGGER live_home_layout_no_update
        BEFORE UPDATE ON live_home_layout
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_home_layout_no_delete",
        """
        CREATE TRIGGER live_home_layout_no_delete
        BEFORE DELETE ON live_home_layout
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


def _layout_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    registry_db = _text(accepted, "registry_db")
    runtime_db = _text(accepted, "runtime_db")
    private_key_name = _text(accepted, "private_key_name")
    public_key_name = _text(accepted, "public_key_name")
    created = _bool_bit(accepted, "created")
    readable = _bool_bit(accepted, "readable")
    if registry_db != _REGISTRY_DB:
        raise ObservationError("history_rewrite")
    if runtime_db != _RUNTIME_DB:
        raise ObservationError("history_rewrite")
    if private_key_name != _PRIVATE_KEY_NAME:
        raise ObservationError("history_rewrite")
    if public_key_name != _PUBLIC_KEY_NAME:
        raise ObservationError("history_rewrite")
    if created is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        registry_db,
        runtime_db,
        private_key_name,
        public_key_name,
        0,
        1,
    )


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


def store_home_layout(
    conn: sqlite3.Connection,
    *,
    sprawl_home: object,
    has_keys: object,
    has_registry: object,
    has_runtime: object,
    has_logs: object,
    has_rooms: object,
    private_key_under_registry: object = False,
    creates_directories: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same layout does not write again."""
    accepted = check_home_layout(
        sprawl_home=sprawl_home,
        has_keys=has_keys,
        has_registry=has_registry,
        has_runtime=has_runtime,
        has_logs=has_logs,
        has_rooms=has_rooms,
        private_key_under_registry=private_key_under_registry,
        creates_directories=creates_directories,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    if accepted["created"] is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _layout_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
