"""Store one live plugin definition after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin definition is written only after check_plugin_definition accepts it.
This module does not copy those rules.
The check returns kind plugin_definition, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin code share row.
A missing kind still records the row.
A plain kind of plugin_definition is the same row.
A kind that is not plugin definition returns without a write.
A kind that is a string subclass of plugin_definition is history_rewrite.
A kind that is a string subclass of another word returns without a write.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool returns without a write.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
The check has no node id and no user id.
This store does not add either one.
Section 1 is the working definition of one plugin.
It is self-contained, sandboxed, and replaceable.
It extends the world only through an approved engine surface.
It does not mutate the kernel.
An idea that names a new primitive is not this definition.
The boundary stays in sprawl_plugin_boundary.py.
The sandbox rule stays in sprawl_plugin_sandbox_rule.py.
The check does not install and does not sandbox a process.
The row records plugin_id, self_contained, sandboxed, replaceable,
uses_engine_surface, extends_world, mutates_kernel, and proposes_primitive,
plus the accepted bit and that the row is readable.
The bools are integers.
self_contained, sandboxed, replaceable, uses_engine_surface, and
extends_world are true on every row.
mutates_kernel and proposes_primitive are false on every row.
Uniqueness is plugin_id.
The same plugin id does not write again.
Another plugin id is another row.
plugin_id is never NULL.
A missing plugin id is history_rewrite.
A plugin id that is not a plain non-empty string is history_rewrite.
A returned plugin id that is a string subclass is history_rewrite.
self_contained, sandboxed, replaceable, uses_engine_surface, or
extends_world missing records as true.
False, or a value that is not a bool, is history_rewrite.
mutates_kernel or proposes_primitive missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
An empty plugin id, or a plugin id whose type is not str, is
plugin_id_missing.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults, including mutates_kernel false,
proposes_primitive false, joins false, and installs false.
joins, installs, holds_sol, writes_balance, routes_sol, and stored stay
off the row.
The check returns each of those false on an accepted reading.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A stored bit that is not a bool returns without a write before that rule.
A result that names a balance, an internal economy, plugin object
semantics, or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not install, does not sandbox a process, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_definition import (
    ObservationError,
    check_plugin_definition,
)

_TABLE = "live_plugin_definition"
_KIND = "plugin_definition"
_TRUE = (
    "self_contained",
    "sandboxed",
    "replaceable",
    "uses_engine_surface",
    "extends_world",
)
_FALSE = (
    "mutates_kernel",
    "proposes_primitive",
)
_OFF = (
    "joins",
    "installs",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_definition (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    self_contained INTEGER NOT NULL,
    sandboxed INTEGER NOT NULL,
    replaceable INTEGER NOT NULL,
    uses_engine_surface INTEGER NOT NULL,
    extends_world INTEGER NOT NULL,
    mutates_kernel INTEGER NOT NULL,
    proposes_primitive INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_definition (
    kind,
    plugin_id,
    self_contained,
    sandboxed,
    replaceable,
    uses_engine_surface,
    extends_world,
    mutates_kernel,
    proposes_primitive,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    self_contained,
    sandboxed,
    replaceable,
    uses_engine_surface,
    extends_world,
    mutates_kernel,
    proposes_primitive,
    accepted,
    readable
FROM live_plugin_definition
WHERE plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_definition table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_definition_no_update",
        """
        CREATE TRIGGER live_plugin_definition_no_update
        BEFORE UPDATE ON live_plugin_definition
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_definition_no_delete",
        """
        CREATE TRIGGER live_plugin_definition_no_delete
        BEFORE DELETE ON live_plugin_definition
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


def _plugin_id(accepted: dict[str, object]) -> str:
    if "plugin_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["plugin_id"]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _fixed(accepted: dict[str, object], field: str, required: bool) -> int:
    if field not in accepted:
        return 1 if required else 0
    value = accepted[field]
    if type(value) is not bool or value is not required:
        raise ObservationError("history_rewrite")
    return 1 if required else 0


def _definition_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    plugin_id = _plugin_id(accepted)
    opened = tuple(_fixed(accepted, field, True) for field in _TRUE)
    closed = tuple(_fixed(accepted, field, False) for field in _FALSE)
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    return (kind, plugin_id, *opened, *closed, 1, 1)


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


def store_plugin_definition(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    self_contained: object,
    sandboxed: object,
    replaceable: object,
    uses_engine_surface: object,
    extends_world: object,
    mutates_kernel: object = False,
    proposes_primitive: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id does not write again."""
    accepted = check_plugin_definition(
        plugin_id=plugin_id,
        self_contained=self_contained,
        sandboxed=sandboxed,
        replaceable=replaceable,
        uses_engine_surface=uses_engine_surface,
        extends_world=extends_world,
        mutates_kernel=mutates_kernel,
        proposes_primitive=proposes_primitive,
        joins=joins,
        installs=installs,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for field in ("stored", "readable"):
        if field in accepted and type(accepted[field]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _definition_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
