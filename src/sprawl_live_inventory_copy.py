"""Store one live inventory copy after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_inventory_copy accepts it.
This module does not copy those rules.
The check returns kind inventory_copy, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_inventory_copy.
This is not live_inventory_stamp.
This store does not call that store.
The stamp row is not replaced.
The check does not copy and it does not move.
action, entry_id, folder, destination_folder, result_entry_id,
content_hash, and permissions stay on the row and are the key.
permissions are stored as newline-separated text, with no trailing newline.
An empty list is empty text.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
action is copy or drag.
An action that is not one of those is history_rewrite.
A permissions whose type is not list is history_rewrite.
A list subclass is history_rewrite.
An empty item is history_rewrite.
A string subclass of an item is history_rewrite.
A repeated item is history_rewrite.
The same seven do not write again.
A different action, entry, folder, destination, result entry, hash, or
permission list is another row.
A whitespace folder is its own row.
needs_copy stays on the row and is not the key.
It is true only for copy.
A missing needs_copy still records as that bit.
A needs_copy that is not a bool is history_rewrite.
A needs_copy that does not match the action is history_rewrite.
result_hash stays off the row.
A planted result_hash is history_rewrite.
A null result_hash still records the row and stays off it.
joins stays off the row.
holds_sol, writes_balance, and routes_sol stay off the row.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not copy and it does not move.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_copy import ObservationError, check_inventory_copy

_TABLE = "live_inventory_copy"
_KIND = "inventory_copy"
_ACTIONS = ("copy", "drag")
_IDS = (
    "entry_id",
    "folder",
    "destination_folder",
    "result_entry_id",
    "content_hash",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)
_PLANTED = ("result_hash",)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_inventory_copy (
    kind TEXT NOT NULL,
    action TEXT NOT NULL,
    entry_id TEXT NOT NULL,
    folder TEXT NOT NULL,
    destination_folder TEXT NOT NULL,
    result_entry_id TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    permissions TEXT NOT NULL,
    needs_copy INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_inventory_copy (
    kind,
    action,
    entry_id,
    folder,
    destination_folder,
    result_entry_id,
    content_hash,
    permissions,
    needs_copy,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    action,
    entry_id,
    folder,
    destination_folder,
    result_entry_id,
    content_hash,
    permissions,
    needs_copy,
    accepted,
    readable
FROM live_inventory_copy
WHERE action = ?
  AND entry_id = ?
  AND folder = ?
  AND destination_folder = ?
  AND result_entry_id = ?
  AND content_hash = ?
  AND permissions = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_copy table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_copy_no_update",
        """
        CREATE TRIGGER live_inventory_copy_no_update
        BEFORE UPDATE ON live_inventory_copy
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_copy_no_delete",
        """
        CREATE TRIGGER live_inventory_copy_no_delete
        BEFORE DELETE ON live_inventory_copy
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


def _planted_off(accepted: dict[str, object]) -> None:
    for name in _PLANTED:
        if name not in accepted:
            continue
        if accepted[name] is not None:
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _action(accepted: dict[str, object]) -> str:
    if "action" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["action"]
    if type(value) is not str or value not in _ACTIONS:
        raise ObservationError("history_rewrite")
    return value


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _permissions_text(accepted: dict[str, object]) -> str:
    if "permissions" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["permissions"]
    if type(value) is not list:
        raise ObservationError("history_rewrite")
    seen: set[str] = set()
    words: list[str] = []
    for item in value:
        if type(item) is not str or item == "" or item in seen:
            raise ObservationError("history_rewrite")
        seen.add(item)
        words.append(item)
    return "\n".join(words)


def _needs_copy(accepted: dict[str, object], action: str) -> int:
    expected = action == "copy"
    if "needs_copy" not in accepted:
        return 1 if expected else 0
    value = accepted["needs_copy"]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _copy_key(accepted: dict[str, object]) -> tuple[object, ...]:
    action = _action(accepted)
    return (
        _row_kind(accepted),
        action,
        *(_text(accepted, field) for field in _IDS),
        _permissions_text(accepted),
        _needs_copy(accepted, action),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:8]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_inventory_copy(
    conn: sqlite3.Connection,
    *,
    action: object,
    entry_id: object,
    folder: object,
    destination_folder: object,
    result_entry_id: object,
    content_hash: object,
    result_hash: object,
    permissions: object,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted copy. The same seven do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_inventory_copy(
        action=action,
        entry_id=entry_id,
        folder=folder,
        destination_folder=destination_folder,
        result_entry_id=result_entry_id,
        content_hash=content_hash,
        result_hash=result_hash,
        permissions=permissions,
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
    _planted_off(accepted)
    key = _copy_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
