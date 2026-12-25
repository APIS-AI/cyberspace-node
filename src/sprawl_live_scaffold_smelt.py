"""Store one live scaffold smelt after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A smelt is written only after check_scaffold_smelt accepts it.
This module does not copy those rules.
The check returns kind scaffold_smelt, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold flow row.
The table is live_scaffold_smelt.
This is not live_scaffold_flow.
This store does not call that store.
This store does not call the layout store.
The flow row is not replaced.
Smelting stays a plugin.
It is not a stage of the node, the scaffold, or the neural viewport.
It stays unbuilt.
The node does not write a weight.
A smelt does not replace the pointer the object already carries.
The identity server, the registry, and KLAW do not sit on the path.
The check does not smelt.
node_id, plugin_id, object_id, and artifact_pointer stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
on_client stays on the row as true and is not the key.
A missing on_client still records as true.
False on_client, or an on_client that is not a bool, is history_rewrite.
plugin stays on the row as true and is not the key.
A missing plugin still records as true.
False plugin, or a plugin that is not a bool, is history_rewrite.
on_path stays on the row as none and is not the key.
A missing on_path still records as none.
An on_path whose type is not str is history_rewrite.
A string subclass of that on_path is history_rewrite.
An on_path that is not none is history_rewrite.
A different on_client, plugin, or on_path for the same four is history_rewrite.
stage stays off the row.
A planted stage is history_rewrite.
A null stage still records the row and stays off it.
writes_weight, replaces_pointer, required, built, core, and smelts stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
Those six flags are not the key.
A different one of those for the same four is history_rewrite.
Uniqueness is node_id, plugin_id, object_id, and artifact_pointer.
The same four do not write again.
This store does not smelt.
A missing kind still records as scaffold_smelt.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not smelt.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_smelt import ObservationError, check_scaffold_smelt

_TABLE = "live_scaffold_smelt"
_KIND = "scaffold_smelt"
_PATH = "none"
_FALSE = (
    "writes_weight",
    "replaces_pointer",
    "required",
    "built",
    "core",
    "smelts",
)
_OFF_STAGE = (
    "stage",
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
CREATE TABLE IF NOT EXISTS live_scaffold_smelt (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    object_id TEXT NOT NULL,
    artifact_pointer TEXT NOT NULL,
    on_client INTEGER NOT NULL,
    plugin INTEGER NOT NULL,
    on_path TEXT NOT NULL,
    writes_weight INTEGER NOT NULL,
    replaces_pointer INTEGER NOT NULL,
    required INTEGER NOT NULL,
    built INTEGER NOT NULL,
    core INTEGER NOT NULL,
    smelts INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_smelt (
    kind,
    node_id,
    plugin_id,
    object_id,
    artifact_pointer,
    on_client,
    plugin,
    on_path,
    writes_weight,
    replaces_pointer,
    required,
    built,
    core,
    smelts,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    plugin_id,
    object_id,
    artifact_pointer,
    on_client,
    plugin,
    on_path,
    writes_weight,
    replaces_pointer,
    required,
    built,
    core,
    smelts,
    accepted,
    readable
FROM live_scaffold_smelt
WHERE node_id = ?
  AND plugin_id = ?
  AND object_id = ?
  AND artifact_pointer = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_smelt table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_smelt_no_update",
        """
        CREATE TRIGGER live_scaffold_smelt_no_update
        BEFORE UPDATE ON live_scaffold_smelt
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_smelt_no_delete",
        """
        CREATE TRIGGER live_scaffold_smelt_no_delete
        BEFORE DELETE ON live_scaffold_smelt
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


def _off_stage(accepted: dict[str, object]) -> None:
    for name in _OFF_STAGE:
        if name in accepted and accepted[name] is not None:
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


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _path(accepted: dict[str, object]) -> str:
    if "on_path" not in accepted:
        return _PATH
    value = accepted["on_path"]
    if type(value) is not str or value != _PATH:
        raise ObservationError("history_rewrite")
    return _PATH


def _smelt_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    plugin_id = _plain(accepted, "plugin_id")
    object_id = _plain(accepted, "object_id")
    artifact_pointer = _plain(accepted, "artifact_pointer")
    on_client = _bit(accepted, "on_client")
    plugin = _bit(accepted, "plugin")
    on_path = _path(accepted)
    _off_stage(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        plugin_id,
        object_id,
        artifact_pointer,
        on_client,
        plugin,
        on_path,
        *flags,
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


def store_scaffold_smelt(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    plugin_id: object,
    object_id: object,
    artifact_pointer: object,
    on_client: object,
    plugin: object,
    writes_weight: object = False,
    replaces_pointer: object = False,
    required: object = False,
    built: object = False,
    core: object = False,
    stage: object = None,
    on_path: object = "none",
    smelts: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted smelt. The same four do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_smelt(
        node_id=node_id,
        plugin_id=plugin_id,
        object_id=object_id,
        artifact_pointer=artifact_pointer,
        on_client=on_client,
        plugin=plugin,
        writes_weight=writes_weight,
        replaces_pointer=replaces_pointer,
        required=required,
        built=built,
        core=core,
        stage=stage,
        on_path=on_path,
        smelts=smelts,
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
    key = _smelt_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
