"""Store one live inventory type after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_inventory_type accepts it.
This module does not copy those rules.
The check returns kind inventory_type, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_inventory_type.
This is not live_bouncer_acceptance.
This store does not call that store.
The acceptance row is not replaced.
The check does not define the type.
plugin_id, definition_id, and label stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
The same three do not write again.
A different plugin is another row.
A different definition is another row.
A different label is another row.
A whitespace label is its own row.
built, handles, core_template, core_handler, template_in_list, and
reject_unknown stay on the row as false and are not the key.
A missing one of those still records as false.
True, or a value that is not a bool, is history_rewrite.
A different one of those for the same three is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
holds_sol, writes_balance, and routes_sol stay off the row.
The check does not take stored.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A missing kind still records as inventory_type.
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
It does not define the type.
It does not ship a template.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_type import ObservationError, check_inventory_type

_TABLE = "live_inventory_type"
_KIND = "inventory_type"
_FALSE_FIELDS = (
    "built",
    "handles",
    "core_template",
    "core_handler",
    "template_in_list",
    "reject_unknown",
)
_IDS = ("plugin_id", "definition_id", "label")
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
CREATE TABLE IF NOT EXISTS live_inventory_type (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    definition_id TEXT NOT NULL,
    label TEXT NOT NULL,
    built INTEGER NOT NULL,
    handles INTEGER NOT NULL,
    core_template INTEGER NOT NULL,
    core_handler INTEGER NOT NULL,
    template_in_list INTEGER NOT NULL,
    reject_unknown INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_inventory_type (
    kind,
    plugin_id,
    definition_id,
    label,
    built,
    handles,
    core_template,
    core_handler,
    template_in_list,
    reject_unknown,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    definition_id,
    label,
    built,
    handles,
    core_template,
    core_handler,
    template_in_list,
    reject_unknown,
    accepted,
    readable
FROM live_inventory_type
WHERE plugin_id = ?
  AND definition_id = ?
  AND label = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_type table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_type_no_update",
        """
        CREATE TRIGGER live_inventory_type_no_update
        BEFORE UPDATE ON live_inventory_type
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_type_no_delete",
        """
        CREATE TRIGGER live_inventory_type_no_delete
        BEFORE DELETE ON live_inventory_type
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


def _type_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        *(_text(accepted, field) for field in _IDS),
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
    return conn.execute(_READ, key[1:4]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_inventory_type(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    definition_id: object,
    label: object,
    core_template: object = False,
    core_handler: object = False,
    built: object = False,
    handles: object = False,
    template_in_list: object = False,
    reject_unknown: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted type. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_inventory_type(
        plugin_id=plugin_id,
        definition_id=definition_id,
        label=label,
        core_template=core_template,
        core_handler=core_handler,
        built=built,
        handles=handles,
        template_in_list=template_in_list,
        reject_unknown=reject_unknown,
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
    key = _type_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
