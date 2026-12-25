"""Store one live plugin-local-storage claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_local_storage accepts it.
This module does not copy those rules.
The row records the kind, the plugin id, that the storage is isolated,
that the claim is not authority, the data environment name, the database
environment name, and that the row is readable.
The check returns the plugin id, the isolated bit, the authority bit, the
data environment name, and the database environment name, so those stay
on the row.
The data directory, schema ownership, a core table, a sibling read,
canonical history, and a specified upgrade stay off the row.
Uniqueness is the plugin id.
The same plugin id does not write again.
A false flag does not change the row.
A different directory of that plugin is the same row.
A trailing slash on that directory is the same row.
A different plugin id is another row.
A bad plugin id is not a row.
A bad directory is not a row.
A host schema is not a row.
A core table is not a row.
A sibling read is not a row.
Canonical history is not a row.
A specified upgrade is not a row.
A different isolated bit for that plugin is history_rewrite and leaves the
row.
A different authority bit for that plugin is history_rewrite and leaves the
row.
A different data environment name for that plugin is history_rewrite and
leaves the row.
A different database environment name for that plugin is history_rewrite
and leaves the row.
A different readable bit for that plugin is history_rewrite and leaves the
row.
A kind that is not plugin local storage returns without a write.
A plugin id that is missing, not a string, or empty is history_rewrite.
An isolated bit that is missing, not a bool, or not true is history_rewrite.
An authority bit that is missing, not a bool, or not false is
history_rewrite.
A data environment name that is missing, not a string, or not
SPRAWL_PLUGIN_DATA_DIR is history_rewrite.
A database environment name that is missing, not a string, or not
SPRAWL_PLUGIN_STATE_DB_PATH is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a data directory, schema ownership, a core table, a
sibling read, canonical history, or a specified upgrade is history_rewrite.
A bad plugin id, a bad directory, a host schema, a core table, a sibling
read, canonical history, a specified upgrade, a dishonest flag, and a hold
of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not create a directory.
It does not open a database.
It does not store the data directory.
It does not read, write, or generate a private key.
The claim is readable, isolated, and is not authority.
The plugin owns the schema inside its own SQLite.
The data directory contains plugins/installed/<plugin_id>/data.
A core table, a sibling read, canonical history, and a specified upgrade
are refused.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_local_storage import (
    ObservationError,
    check_plugin_local_storage,
)

_TABLE = "live_plugin_local_storage"
_KIND = "plugin_local_storage"
_DATA_ENV = "SPRAWL_PLUGIN_DATA_DIR"
_DB_ENV = "SPRAWL_PLUGIN_STATE_DB_PATH"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "data_dir",
    "owns_schema",
    "core_table",
    "sibling_read",
    "canonical_history",
    "upgrade_specified",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_local_storage (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    isolated INTEGER NOT NULL,
    authority INTEGER NOT NULL,
    data_env TEXT NOT NULL,
    db_env TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_local_storage (
    kind, plugin_id, isolated, authority, data_env, db_env, readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, plugin_id, isolated, authority, data_env, db_env, readable
FROM live_plugin_local_storage
WHERE kind = ? AND plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_local_storage table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_local_storage_no_update",
        """
        CREATE TRIGGER live_plugin_local_storage_no_update
        BEFORE UPDATE ON live_plugin_local_storage
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_local_storage_no_delete",
        """
        CREATE TRIGGER live_plugin_local_storage_no_delete
        BEFORE DELETE ON live_plugin_local_storage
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


def _env_name(accepted: dict[str, object], name: str, expected: str) -> str:
    value = accepted.get(name)
    if type(value) is not str or value != expected:
        raise ObservationError("history_rewrite")
    return value


def _storage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    plugin_id = accepted.get("plugin_id")
    if type(plugin_id) is not str or plugin_id == "":
        raise ObservationError("history_rewrite")
    isolated = _bool_bit(accepted, "isolated")
    if isolated is not True:
        raise ObservationError("history_rewrite")
    authority = _bool_bit(accepted, "authority")
    if authority is not False:
        raise ObservationError("history_rewrite")
    data_env = _env_name(accepted, "data_env", _DATA_ENV)
    db_env = _env_name(accepted, "db_env", _DB_ENV)
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        plugin_id,
        1,
        0,
        data_env,
        db_env,
        1,
    )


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


def store_plugin_local_storage(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    data_dir: object,
    owns_schema: object = True,
    core_table: object = False,
    sibling_read: object = False,
    canonical_history: object = False,
    upgrade_specified: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same plugin does not write again."""
    accepted = check_plugin_local_storage(
        plugin_id=plugin_id,
        data_dir=data_dir,
        owns_schema=owns_schema,
        core_table=core_table,
        sibling_read=sibling_read,
        canonical_history=canonical_history,
        upgrade_specified=upgrade_specified,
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
