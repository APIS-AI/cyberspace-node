"""Store one live plugin artifact list after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin artifact list is written only after check_plugin_artifact_list
accepts it.
This module does not copy those rules.
The check returns kind plugin_artifact_list, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin file action row.
The check has a parcel_id.
The subject the check returns is the stripped parcel_id.
This store does not add a node id or a user id.
This store does not list artifacts.
It does not call check_plugin_file_action.
That reading is already stored.
It is not this list.
One reading is the stripped parcel_id.
Uniqueness is parcel_id.
The same stripped id does not write again.
Another parcel is another row.
A primary key on parcel_id is fine.
Surrounding spaces collapse.
Internal spaces stay.
The store passes the check's stripped text through.
action_id, permission_id, and scope stay on the row and are not the key.
A different one of those for the same reading is history_rewrite and leaves
the row.
action_id is artifacts.list.
permission_id is datapipes.artifacts.read.
scope is session.
A missing one of those still records that text.
listed, reads_document, returns_path, delegable, and joins stay off the row.
They are false on an accepted reading.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
A missing one of those still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
lists and delegates are inputs.
They are not on the result.
A result that names one of them, and the value is not false, is
history_rewrite.
A false one still records the row and stays off it.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not list artifacts, does not join, and does not read a document.
It does not store a path or a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_artifact_list import (
    ObservationError,
    check_plugin_artifact_list,
)

_TABLE = "live_plugin_artifact_list"
_KIND = "plugin_artifact_list"
_ACTION = "artifacts.list"
_PERMISSION = "datapipes.artifacts.read"
_SCOPE = "session"
_OFF = (
    "listed",
    "reads_document",
    "returns_path",
    "delegable",
    "joins",
    "lists",
    "delegates",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_artifact_list (
    kind TEXT NOT NULL,
    parcel_id TEXT NOT NULL,
    action_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (parcel_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_artifact_list (
    kind,
    parcel_id,
    action_id,
    permission_id,
    scope,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    parcel_id,
    action_id,
    permission_id,
    scope,
    accepted,
    readable
FROM live_plugin_artifact_list
WHERE parcel_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_artifact_list table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_artifact_list_no_update",
        """
        CREATE TRIGGER live_plugin_artifact_list_no_update
        BEFORE UPDATE ON live_plugin_artifact_list
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_artifact_list_no_delete",
        """
        CREATE TRIGGER live_plugin_artifact_list_no_delete
        BEFORE DELETE ON live_plugin_artifact_list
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _OFF:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _parcel(accepted: dict[str, object]) -> str:
    if "parcel_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["parcel_id"]
    if type(value) is not str or value == "" or value != value.strip():
        raise ObservationError("history_rewrite")
    return value


def _label(accepted: dict[str, object], field: str, want: str) -> str:
    if field not in accepted:
        return want
    value = accepted[field]
    if type(value) is not str or value != want:
        raise ObservationError("history_rewrite")
    return want


def _accepted_bit(accepted: dict[str, object]) -> int:
    if "accepted" not in accepted:
        return 1
    value = accepted["accepted"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _readable(accepted: dict[str, object]) -> int:
    if "readable" not in accepted:
        return 1
    value = accepted["readable"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _table_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _parcel(accepted),
        _label(accepted, "action_id", _ACTION),
        _label(accepted, "permission_id", _PERMISSION),
        _label(accepted, "scope", _SCOPE),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_artifact_list(
    conn: sqlite3.Connection,
    *,
    parcel_id: object,
    reads_document: object = False,
    returns_path: object = False,
    lists: object = False,
    delegates: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted list. The same parcel does not write again."""
    accepted = check_plugin_artifact_list(
        parcel_id=parcel_id,
        reads_document=reads_document,
        returns_path=returns_path,
        lists=lists,
        delegates=delegates,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _table_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
