"""Store one live plugin file action after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin file action is written only after check_plugin_file_action
accepts it.
This module does not copy those rules.
The check returns kind plugin_file_action, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin network fetch row.
The check has an action and a root.
The subject the check returns is part of that same row.
This store does not add a node id or a user id.
This store does not read a file and does not write a file.
It does not call check_plugin_network_fetch.
That reading is already stored.
It is not this file action.
One reading is one action, one root, one path, one access, and one body size.
Uniqueness is action_id, root, path, access, and body_bytes.
The same reading does not write again.
Another action, root, path, access, or body size is another row.
A primary key on those five is fine.
The root and the path are not stripped here.
The store passes the check's text through.
permission_id and scope stay on the row and are not the key.
A different one of those for the same reading is history_rewrite and leaves
the row.
permission_id is files.external.
scope is owner_files.
A missing one of those still records that text.
A body size is 0 through 1048576.
A read or a list has body size 0.
A missing size is history_rewrite.
performed, returns_path, delegable, and joins stay off the row.
They are false on an accepted reading.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
A missing one of those still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
owner_scope, granted, performs, delegates, and body are not on the result.
A result that names one of them, and the value is not false, is
history_rewrite.
A false one still records the row and stays off it.
The return leaves those false flags off.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The body text stays off the row.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not read a file, does not write a file, and does not join.
It does not store a body or a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_file_action import (
    ObservationError,
    check_plugin_file_action,
)

_TABLE = "live_plugin_file_action"
_KIND = "plugin_file_action"
_ACTIONS = frozenset({"files.read", "files.write", "files.list"})
_PERMISSION = "files.external"
_SCOPE = "owner_files"
_ROOT_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-"
)
_MAX_BODY = 1024 * 1024
_MAX_DEPTH = 16
_OFF = (
    "performed",
    "returns_path",
    "delegable",
    "joins",
    "owner_scope",
    "granted",
    "performs",
    "delegates",
    "body",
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
CREATE TABLE IF NOT EXISTS live_plugin_file_action (
    kind TEXT NOT NULL,
    action_id TEXT NOT NULL,
    root TEXT NOT NULL,
    path TEXT NOT NULL,
    access TEXT NOT NULL,
    body_bytes INTEGER NOT NULL,
    permission_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (action_id, root, path, access, body_bytes)
)
"""

_INSERT = """
INSERT INTO live_plugin_file_action (
    kind,
    action_id,
    root,
    path,
    access,
    body_bytes,
    permission_id,
    scope,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    action_id,
    root,
    path,
    access,
    body_bytes,
    permission_id,
    scope,
    accepted,
    readable
FROM live_plugin_file_action
WHERE action_id = ?
  AND root = ?
  AND path = ?
  AND access = ?
  AND body_bytes = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_file_action table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_file_action_no_update",
        """
        CREATE TRIGGER live_plugin_file_action_no_update
        BEFORE UPDATE ON live_plugin_file_action
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_file_action_no_delete",
        """
        CREATE TRIGGER live_plugin_file_action_no_delete
        BEFORE DELETE ON live_plugin_file_action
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


def _action(accepted: dict[str, object]) -> str:
    if "action_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["action_id"]
    if type(value) is not str or value not in _ACTIONS:
        raise ObservationError("history_rewrite")
    return value


def _root(accepted: dict[str, object]) -> str:
    if "root" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["root"]
    if (
        type(value) is not str
        or value == ""
        or len(value) > 64
        or any(ch not in _ROOT_CHARS for ch in value)
    ):
        raise ObservationError("history_rewrite")
    return value


def _path(accepted: dict[str, object], action: str) -> str:
    if "path" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["path"]
    if type(value) is not str:
        raise ObservationError("history_rewrite")
    if value == "":
        if action == "files.list":
            return ""
        raise ObservationError("history_rewrite")
    if (
        len(value) > 512
        or value.startswith("/")
        or value.startswith("\\")
        or "\\" in value
        or "\x00" in value
        or any(ord(ch) < 32 for ch in value)
    ):
        raise ObservationError("history_rewrite")
    parts = value.split("/")
    if len(parts) > _MAX_DEPTH:
        raise ObservationError("history_rewrite")
    for part in parts:
        if part in {"", ".", ".."} or len(part) > 255:
            raise ObservationError("history_rewrite")
    return value


def _access(accepted: dict[str, object], action: str) -> str:
    if "access" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["access"]
    if type(value) is not str or value not in {"read", "write"}:
        raise ObservationError("history_rewrite")
    if action == "files.write" and value != "write":
        raise ObservationError("history_rewrite")
    return value


def _size(accepted: dict[str, object], action: str) -> int:
    if "body_bytes" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["body_bytes"]
    if type(value) is not int or value < 0 or value > _MAX_BODY:
        raise ObservationError("history_rewrite")
    if action != "files.write" and value != 0:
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
    action = _action(accepted)
    return (
        _row_kind(accepted),
        action,
        _root(accepted),
        _path(accepted, action),
        _access(accepted, action),
        _size(accepted, action),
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
    return conn.execute(_READ, (key[1], key[2], key[3], key[4], key[5])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


_ABSENT = ("owner_scope", "granted", "performs", "delegates", "body")


def _returned(accepted: dict[str, object]) -> dict[str, object]:
    for name in _ABSENT:
        if name in accepted and accepted[name] is False:
            accepted.pop(name)
    return accepted


def store_plugin_file_action(
    conn: sqlite3.Connection,
    *,
    action_id: object,
    root: object,
    path: object = "",
    body: object = None,
    owner_scope: object = True,
    granted: object = True,
    access: object = "read",
    returns_path: object = False,
    performs: object = False,
    delegates: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted file action. The same reading does not write again."""
    accepted = check_plugin_file_action(
        action_id=action_id,
        root=root,
        path=path,
        body=body,
        owner_scope=owner_scope,
        granted=granted,
        access=access,
        returns_path=returns_path,
        performs=performs,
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
            return _returned(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _returned(accepted)
