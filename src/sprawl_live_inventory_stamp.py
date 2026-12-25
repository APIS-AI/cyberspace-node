"""Store one live inventory stamp after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_inventory_stamp accepts it.
This module does not copy those rules.
The check returns kind inventory_stamp, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_inventory_stamp.
This is not live_inventory_type.
This store does not call that store.
The type row is not replaced.
The check does not stamp.
plugin_id, definition_id, folder, entry_id, second_entry_id, and content_hash
stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
The same six do not write again.
A different plugin is another row.
A different definition is another row.
A different folder is another row.
A different entry is another row.
A different second entry is another row.
A different hash is another row.
A whitespace folder is its own row.
plugin_on stays on the row as true and is not the key.
A missing plugin_on still records as true.
False plugin_on, or a plugin_on that is not a bool, is history_rewrite.
caller_body stays on the row as false and is not the key.
A missing caller_body still records as false.
True caller_body, or a caller_body that is not a bool, is history_rewrite.
bytes_once stays on the row as true and is not the key.
A missing bytes_once still records as true.
False bytes_once, or a bytes_once that is not a bool, is history_rewrite.
A different plugin_on, caller_body, or bytes_once for the same six is
history_rewrite.
second_hash stays off the row.
The check does not return it.
A planted second_hash is history_rewrite.
A null second_hash still records the row and stays off it.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
holds_sol, writes_balance, and routes_sol stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as inventory_stamp.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not stamp.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_stamp import ObservationError, check_inventory_stamp

_TABLE = "live_inventory_stamp"
_KIND = "inventory_stamp"
_IDS = (
    "plugin_id",
    "definition_id",
    "folder",
    "entry_id",
    "second_entry_id",
    "content_hash",
)
_TRUE_FIELDS = ("plugin_on", "bytes_once")
_FALSE_FIELDS = ("caller_body",)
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
_PLANTED = ("second_hash",)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_inventory_stamp (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    definition_id TEXT NOT NULL,
    folder TEXT NOT NULL,
    entry_id TEXT NOT NULL,
    second_entry_id TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    plugin_on INTEGER NOT NULL,
    caller_body INTEGER NOT NULL,
    bytes_once INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_inventory_stamp (
    kind,
    plugin_id,
    definition_id,
    folder,
    entry_id,
    second_entry_id,
    content_hash,
    plugin_on,
    caller_body,
    bytes_once,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    definition_id,
    folder,
    entry_id,
    second_entry_id,
    content_hash,
    plugin_on,
    caller_body,
    bytes_once,
    accepted,
    readable
FROM live_inventory_stamp
WHERE plugin_id = ?
  AND definition_id = ?
  AND folder = ?
  AND entry_id = ?
  AND second_entry_id = ?
  AND content_hash = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_stamp table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_stamp_no_update",
        """
        CREATE TRIGGER live_inventory_stamp_no_update
        BEFORE UPDATE ON live_inventory_stamp
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_stamp_no_delete",
        """
        CREATE TRIGGER live_inventory_stamp_no_delete
        BEFORE DELETE ON live_inventory_stamp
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


def _stamp_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        *(_text(accepted, field) for field in _IDS),
        *(_bit(accepted, field) for field in _TRUE_FIELDS[:1]),
        *(_false_bit(accepted, field) for field in _FALSE_FIELDS),
        *(_bit(accepted, field) for field in _TRUE_FIELDS[1:]),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_inventory_stamp(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    definition_id: object,
    folder: object,
    entry_id: object,
    second_entry_id: object,
    content_hash: object,
    second_hash: object,
    plugin_on: object,
    caller_body: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted stamp. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_inventory_stamp(
        plugin_id=plugin_id,
        definition_id=definition_id,
        folder=folder,
        entry_id=entry_id,
        second_entry_id=second_entry_id,
        content_hash=content_hash,
        second_hash=second_hash,
        plugin_on=plugin_on,
        caller_body=caller_body,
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
    key = _stamp_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
