"""Store one live inventory edit after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_inventory_edit accepts it.
This module does not copy those rules.
The check returns kind inventory_edit, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_inventory_edit.
This is not live_inventory_read.
This store does not call that store.
The read row is not replaced.
The check does not edit.
plugin_id, entry_id, other_entry_id, prior_hash, next_hash, and other_hash
stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
other_hash equals prior_hash.
An other_hash that does not equal prior_hash is history_rewrite.
The same six do not write again.
A different plugin, entry, other entry, prior hash, or next hash is another row.
A whitespace prior hash is its own row.
A whitespace entry is its own row.
plugin_on stays on the row as true and is not the key.
A missing plugin_on still records as true.
False plugin_on, or a plugin_on that is not a bool, is history_rewrite.
pointer_moved stays on the row and is not the key.
It is true only when prior_hash and next_hash differ.
A missing pointer_moved still records as that bit.
A pointer_moved that is not a bool is history_rewrite.
A pointer_moved that does not match the hashes is history_rewrite.
new_body stays on the row and is not the key.
It is true only when prior_hash and next_hash differ.
A missing new_body still records as that bit.
A new_body that is not a bool is history_rewrite.
A new_body that does not match the hashes is history_rewrite.
A different plugin_on, pointer_moved, or new_body for the same six
is history_rewrite.
joins stays off the row.
holds_sol, writes_balance, and routes_sol stay off the row.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not edit.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_edit import ObservationError, check_inventory_edit

_TABLE = "live_inventory_edit"
_KIND = "inventory_edit"
_IDS = (
    "plugin_id",
    "entry_id",
    "other_entry_id",
    "prior_hash",
    "next_hash",
    "other_hash",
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

_CREATE = """
CREATE TABLE IF NOT EXISTS live_inventory_edit (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    entry_id TEXT NOT NULL,
    other_entry_id TEXT NOT NULL,
    prior_hash TEXT NOT NULL,
    next_hash TEXT NOT NULL,
    other_hash TEXT NOT NULL,
    plugin_on INTEGER NOT NULL,
    pointer_moved INTEGER NOT NULL,
    new_body INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_inventory_edit (
    kind,
    plugin_id,
    entry_id,
    other_entry_id,
    prior_hash,
    next_hash,
    other_hash,
    plugin_on,
    pointer_moved,
    new_body,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    entry_id,
    other_entry_id,
    prior_hash,
    next_hash,
    other_hash,
    plugin_on,
    pointer_moved,
    new_body,
    accepted,
    readable
FROM live_inventory_edit
WHERE plugin_id = ?
  AND entry_id = ?
  AND other_entry_id = ?
  AND prior_hash = ?
  AND next_hash = ?
  AND other_hash = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_edit table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_edit_no_update",
        """
        CREATE TRIGGER live_inventory_edit_no_update
        BEFORE UPDATE ON live_inventory_edit
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_edit_no_delete",
        """
        CREATE TRIGGER live_inventory_edit_no_delete
        BEFORE DELETE ON live_inventory_edit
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


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _match_bit(accepted: dict[str, object], field: str, expected: bool) -> int:
    if field not in accepted:
        return 1 if expected else 0
    value = accepted[field]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _edit_key(accepted: dict[str, object]) -> tuple[object, ...]:
    plugin, entry, other, prior, nxt, kept = (
        _text(accepted, field) for field in _IDS
    )
    if kept != prior:
        raise ObservationError("history_rewrite")
    changed = prior != nxt
    return (
        _row_kind(accepted),
        plugin,
        entry,
        other,
        prior,
        nxt,
        kept,
        _bit(accepted, "plugin_on"),
        _match_bit(accepted, "pointer_moved", changed),
        _match_bit(accepted, "new_body", changed),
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


def store_inventory_edit(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    entry_id: object,
    other_entry_id: object,
    prior_hash: object,
    next_hash: object,
    other_hash: object,
    pointer_moved: object,
    new_body: object,
    plugin_on: object,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted edit. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_inventory_edit(
        plugin_id=plugin_id,
        entry_id=entry_id,
        other_entry_id=other_entry_id,
        prior_hash=prior_hash,
        next_hash=next_hash,
        other_hash=other_hash,
        pointer_moved=pointer_moved,
        new_body=new_body,
        plugin_on=plugin_on,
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
    key = _edit_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
