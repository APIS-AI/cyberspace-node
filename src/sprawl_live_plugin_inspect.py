"""Store one live plugin inspect after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin inspect is written only after check_plugin_inspect accepts it.
This module does not copy those rules.
The check returns kind plugin_inspect, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin unsubscribe row.
The check has a plugin id.
That is the row, with the surface and the target key.
This store does not add a node id or a user id.
The target's named value stays off the row.
This store does not inspect.
One reading is one plugin, one surface, and one target key.
Uniqueness is plugin_id, surface_kind, and target_key.
The same triple does not write again.
Another target key is another row.
Another surface is another row.
Another plugin is another row.
None of them is ever NULL.
implemented stays on the row and is not the key.
A different implemented bit for the same triple is history_rewrite and
leaves the row.
The surfaces are room, object, permission_surface, and plugin_context.
room names room_id.
object names object_id.
permission_surface names room_id or node_id, and not both.
plugin_context names plugin_id.
The target is one entry.
The named value stays off the row.
implemented is false on every row.
A claim that inspect is implemented, implemented true, is unsupported_op
and writes nothing.
The check does not inspect.
This store does not inspect.
It does not join.
The row records kind, plugin_id, surface_kind, target_key, and implemented,
plus the accepted bit and that the row is readable.
The bools are integers.
surface_kind and target_key are text and are never empty.
A missing kind still records the row.
A plain kind of plugin_inspect is the same row.
A kind that is not plugin_inspect is history_rewrite.
A kind that is a string subclass is history_rewrite.
A string subclass of another word is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool is history_rewrite.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write before that rule.
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A string subclass of a plugin id is history_rewrite.
A missing surface, an empty surface, or a surface whose type is not str is
history_rewrite.
A returned surface that is not room, object, permission_surface, or
plugin_context is history_rewrite.
A string subclass of a surface is history_rewrite.
A missing target key, an empty target key, or a target key that is not a
string is history_rewrite when it is not a str subclass of an allowed key.
A returned target key that is a str subclass of an allowed key for that
surface still records as that plain key.
The check accepts that key.
The row stores the plain string.
A target key that is not allowed for the surface is history_rewrite.
room allows room_id.
object allows object_id.
permission_surface allows room_id and node_id.
plugin_context allows plugin_id.
implemented missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str, type is dict, and type is bool.
A string subclass is not a string.
A dict subclass is not a dict.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: implemented false, inspects false,
joins false, stores false, holds_sol false, writes_balance false, and
routes_sol false.
plugin_id, surface_kind, and target have no defaults.
The store passes them through.
inspects, joins, stores, holds_sol, writes_balance, routes_sol, and stored
stay off the row.
The target's named value stays off the row.
The check returns joins, implemented, inspects, holds_sol, writes_balance,
routes_sol, and stored false on an accepted reading.
It does not return stores.
implemented is false and stays on the row.
A missing joins, inspects, holds_sol, writes_balance, routes_sol, or stored
still records the row.
One of those that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not inspect and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_inspect import ObservationError, check_plugin_inspect

_TABLE = "live_plugin_inspect"
_KIND = "plugin_inspect"
_SURFACES = {
    "room": ("room_id",),
    "object": ("object_id",),
    "permission_surface": ("node_id", "room_id"),
    "plugin_context": ("plugin_id",),
}
_OFF = (
    "inspects",
    "joins",
    "stores",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_inspect (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    surface_kind TEXT NOT NULL,
    target_key TEXT NOT NULL,
    implemented INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id, surface_kind, target_key)
)
"""

_INSERT = """
INSERT INTO live_plugin_inspect (
    kind,
    plugin_id,
    surface_kind,
    target_key,
    implemented,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    surface_kind,
    target_key,
    implemented,
    accepted,
    readable
FROM live_plugin_inspect
WHERE plugin_id = ? AND surface_kind = ? AND target_key = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_inspect table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_inspect_no_update",
        """
        CREATE TRIGGER live_plugin_inspect_no_update
        BEFORE UPDATE ON live_plugin_inspect
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_inspect_no_delete",
        """
        CREATE TRIGGER live_plugin_inspect_no_delete
        BEFORE DELETE ON live_plugin_inspect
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


def _present(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _surface(accepted: dict[str, object]) -> str:
    if "surface_kind" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["surface_kind"]
    if type(value) is not str or value not in _SURFACES:
        raise ObservationError("history_rewrite")
    return value


def _target_key(accepted: dict[str, object], surface: str) -> str:
    if "target_key" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["target_key"]
    allowed = _SURFACES[surface]
    if type(value) is str:
        if value in allowed:
            return value
        raise ObservationError("history_rewrite")
    if isinstance(value, str):
        for plain in allowed:
            if value == plain:
                return plain
    raise ObservationError("history_rewrite")


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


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


def _inspect_key(accepted: dict[str, object]) -> tuple[object, ...]:
    surface = _surface(accepted)
    return (
        _row_kind(accepted),
        _present(accepted, "plugin_id"),
        surface,
        _target_key(accepted, surface),
        _false_bit(accepted, "implemented"),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[2], key[3])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_inspect(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    surface_kind: object,
    target: object,
    implemented: object = False,
    inspects: object = False,
    joins: object = False,
    stores: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same triple does not write again."""
    accepted = check_plugin_inspect(
        plugin_id=plugin_id,
        surface_kind=surface_kind,
        target=target,
        implemented=implemented,
        inspects=inspects,
        joins=joins,
        stores=stores,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _inspect_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
