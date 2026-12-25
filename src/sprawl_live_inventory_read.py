"""Store one live inventory read after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_inventory_read accepts it.
This module does not copy those rules.
The check returns kind inventory_read, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_inventory_read.
This is not live_inventory_header.
This store does not call that store.
The header row is not replaced.
The check does not carry a body.
plugin_id, label, folder, and step stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
step is folders, headers, or body.
A step that is not one of those is history_rewrite.
The same four do not write again.
A different plugin, label, folder, or step is another row.
A whitespace folder is its own row.
A whitespace label is its own row.
opened stays on the row and is not the key.
It is false only for folders.
It is true for headers and for body.
A missing opened still records as that bit.
An opened that is not a bool is history_rewrite.
An opened that does not match the step is history_rewrite.
includes_body stays on the row and is not the key.
It is true only for body.
A missing includes_body still records as that bit.
An includes_body that is not a bool is history_rewrite.
An includes_body that does not match the step is history_rewrite.
includes_template stays on the row as false and is not the key.
A missing includes_template still records as false.
True includes_template, or an includes_template that is not a bool,
is history_rewrite.
carries_bytes stays on the row as false and is not the key.
A missing carries_bytes still records as false.
True carries_bytes, or a carries_bytes that is not a bool, is history_rewrite.
A different opened, includes_body, includes_template, or carries_bytes
for the same four is history_rewrite.
joins stays off the row.
holds_sol, writes_balance, and routes_sol stay off the row.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not carry a body.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_read import ObservationError, check_inventory_read

_TABLE = "live_inventory_read"
_KIND = "inventory_read"
_STEPS = ("folders", "headers", "body")
_IDS = (
    "plugin_id",
    "label",
    "folder",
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
CREATE TABLE IF NOT EXISTS live_inventory_read (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    label TEXT NOT NULL,
    folder TEXT NOT NULL,
    step TEXT NOT NULL,
    opened INTEGER NOT NULL,
    includes_body INTEGER NOT NULL,
    includes_template INTEGER NOT NULL,
    carries_bytes INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_inventory_read (
    kind,
    plugin_id,
    label,
    folder,
    step,
    opened,
    includes_body,
    includes_template,
    carries_bytes,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    label,
    folder,
    step,
    opened,
    includes_body,
    includes_template,
    carries_bytes,
    accepted,
    readable
FROM live_inventory_read
WHERE plugin_id = ?
  AND label = ?
  AND folder = ?
  AND step = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_read table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_read_no_update",
        """
        CREATE TRIGGER live_inventory_read_no_update
        BEFORE UPDATE ON live_inventory_read
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_read_no_delete",
        """
        CREATE TRIGGER live_inventory_read_no_delete
        BEFORE DELETE ON live_inventory_read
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


def _step(accepted: dict[str, object]) -> str:
    if "step" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["step"]
    if type(value) is not str or value not in _STEPS:
        raise ObservationError("history_rewrite")
    return value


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


def _read_key(accepted: dict[str, object]) -> tuple[object, ...]:
    step = _step(accepted)
    return (
        _row_kind(accepted),
        *(_text(accepted, field) for field in _IDS),
        step,
        _match_bit(accepted, "opened", step != "folders"),
        _match_bit(accepted, "includes_body", step == "body"),
        _false_bit(accepted, "includes_template"),
        _false_bit(accepted, "carries_bytes"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:5]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_inventory_read(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    label: object,
    folder: object,
    step: object,
    opened: object,
    includes_template: object = False,
    includes_body: object = False,
    carries_bytes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted read. The same four do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_inventory_read(
        plugin_id=plugin_id,
        label=label,
        folder=folder,
        step=step,
        opened=opened,
        includes_template=includes_template,
        includes_body=includes_body,
        carries_bytes=carries_bytes,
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
    key = _read_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
