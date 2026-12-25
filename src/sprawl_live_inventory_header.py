"""Store one live inventory header after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_inventory_header accepts it.
This module does not copy those rules.
The check returns kind inventory_header, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_inventory_header.
This is not live_inventory_copy.
This store does not call that store.
The copy row is not replaced.
The check does not read a body.
entry_id, folder, name, permissions, definition_id, plugin_id, content_hash,
and personal_folder stay on the row and are the key.
permissions are stored as newline-separated text, with no trailing newline.
An empty list is empty text.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A permissions whose type is not list is history_rewrite.
A list subclass is history_rewrite.
An empty item is history_rewrite.
A string subclass of an item is history_rewrite.
A repeated item is history_rewrite.
The same eight do not write again.
A different entry, folder, name, permission list, definition, plugin, hash,
or personal folder is another row.
A different permission order is another row.
A whitespace folder, name, or personal folder is its own row.
skeleton_folder stays on the row as object and is not the key.
A missing skeleton_folder still records as object.
A skeleton_folder that is not that plain string is history_rewrite.
A string subclass of that folder is history_rewrite.
skeleton_count stays on the row as 0 and is not the key.
A missing skeleton_count still records as 0.
A skeleton_count whose type is not int, or that is not 0, is history_rewrite.
A bool is not that int.
includes_body stays on the row as false and is not the key.
personal_in_skeleton stays on the row as false and is not the key.
A missing one of those still records as false.
True, or a value that is not a bool, is history_rewrite.
A different skeleton folder, count, body bit, or personal bit for the same
eight is history_rewrite.
joins stays off the row.
holds_sol, writes_balance, and routes_sol stay off the row.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not read a body.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_header import ObservationError, check_inventory_header

_TABLE = "live_inventory_header"
_KIND = "inventory_header"
_SKELETON = "object"
_IDS = (
    "entry_id",
    "folder",
    "name",
    "definition_id",
    "plugin_id",
    "content_hash",
    "personal_folder",
)
_FALSE_FIELDS = ("includes_body", "personal_in_skeleton")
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

_CREATE = """
CREATE TABLE IF NOT EXISTS live_inventory_header (
    kind TEXT NOT NULL,
    entry_id TEXT NOT NULL,
    folder TEXT NOT NULL,
    name TEXT NOT NULL,
    permissions TEXT NOT NULL,
    definition_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    personal_folder TEXT NOT NULL,
    skeleton_folder TEXT NOT NULL,
    skeleton_count INTEGER NOT NULL,
    includes_body INTEGER NOT NULL,
    personal_in_skeleton INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_inventory_header (
    kind,
    entry_id,
    folder,
    name,
    permissions,
    definition_id,
    plugin_id,
    content_hash,
    personal_folder,
    skeleton_folder,
    skeleton_count,
    includes_body,
    personal_in_skeleton,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    entry_id,
    folder,
    name,
    permissions,
    definition_id,
    plugin_id,
    content_hash,
    personal_folder,
    skeleton_folder,
    skeleton_count,
    includes_body,
    personal_in_skeleton,
    accepted,
    readable
FROM live_inventory_header
WHERE entry_id = ?
  AND folder = ?
  AND name = ?
  AND permissions = ?
  AND definition_id = ?
  AND plugin_id = ?
  AND content_hash = ?
  AND personal_folder = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_header table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_header_no_update",
        """
        CREATE TRIGGER live_inventory_header_no_update
        BEFORE UPDATE ON live_inventory_header
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_header_no_delete",
        """
        CREATE TRIGGER live_inventory_header_no_delete
        BEFORE DELETE ON live_inventory_header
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


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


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


def _skeleton(accepted: dict[str, object]) -> str:
    if "skeleton_folder" not in accepted:
        return _SKELETON
    value = accepted["skeleton_folder"]
    if type(value) is not str or value != _SKELETON:
        raise ObservationError("history_rewrite")
    return _SKELETON


def _count(accepted: dict[str, object]) -> int:
    if "skeleton_count" not in accepted:
        return 0
    value = accepted["skeleton_count"]
    if type(value) is not int or value != 0:
        raise ObservationError("history_rewrite")
    return 0


def _header_key(accepted: dict[str, object]) -> tuple[object, ...]:
    entry, folder, name, definition, plugin, digest, personal = (
        _text(accepted, field) for field in _IDS
    )
    return (
        _row_kind(accepted),
        entry,
        folder,
        name,
        _permissions_text(accepted),
        definition,
        plugin,
        digest,
        personal,
        _skeleton(accepted),
        _count(accepted),
        *(_false_bit(accepted, field) for field in _FALSE_FIELDS),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:9]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_inventory_header(
    conn: sqlite3.Connection,
    *,
    entry_id: object,
    folder: object,
    name: object,
    permissions: object,
    definition_id: object,
    plugin_id: object,
    content_hash: object,
    skeleton_folder: object,
    skeleton_count: object,
    personal_folder: object,
    includes_body: object = False,
    personal_in_skeleton: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted header. The same eight do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_inventory_header(
        entry_id=entry_id,
        folder=folder,
        name=name,
        permissions=permissions,
        definition_id=definition_id,
        plugin_id=plugin_id,
        content_hash=content_hash,
        skeleton_folder=skeleton_folder,
        skeleton_count=skeleton_count,
        personal_folder=personal_folder,
        includes_body=includes_body,
        personal_in_skeleton=personal_in_skeleton,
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
    key = _header_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
