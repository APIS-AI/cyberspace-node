"""Store one live plugin practical reading after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin practical reading is written only after check_plugin_practical
accepts it.
This module does not copy those rules.
The check returns kind plugin_practical, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin decision row.
A missing kind still records the row.
The return carries plugin_practical when the check left kind off.
A plain kind of plugin_practical is the same row.
A kind that is not plugin_practical is history_rewrite.
A kind that is a string subclass is history_rewrite.
A string subclass of another word is history_rewrite.
A readable bit that is missing still records the row.
The return carries readable true when the check left it off.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool is history_rewrite.
A missing stored bit still records the row.
The return carries stored false when the check left it off.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write before that rule.
The check has no node id and no user id.
This store does not add either one.
Section 15 is the early V3 preference.
Publishing a manifest stays in sprawl_plugin_manifest.py.
This store does not call that module.
One reading is one plugin.
scope is the plain string room or object.
A room scope names room_id and object_id is None.
An object scope names object_id and room_id is None.
store is the plain string plugin_sqlite.
action_path is the plain string inspect_execute.
manifest is the plain string explicit.
early_v3 is true on every row.
core_schema_edit, custom_route, implied_behavior, and freezes_later are
false on every row.
A core schema edit is not this reading.
A custom route is not this reading.
Implied behavior is not this reading.
The check does not install, does not edit a schema, and does not freeze a
later rule.
The row records kind, plugin_id, scope, room_id, object_id, store,
action_path, manifest, early_v3, core_schema_edit, custom_route,
implied_behavior, and freezes_later, plus the accepted bit and that the
row is readable.
The bools are integers.
room_id is NULL when the check returned None.
object_id is NULL when the check returned None.
store is plugin_sqlite on every row.
action_path is inspect_execute on every row.
manifest is explicit on every row.
early_v3 is true on every row.
core_schema_edit, custom_route, implied_behavior, and freezes_later are
false on every row.
Uniqueness is plugin_id.
The same plugin id does not write again.
Another plugin id is another row.
plugin_id is never NULL.
scope, room_id, and object_id stay on the row and are not the key.
A different scope, room id, or object id for the same plugin id is
history_rewrite and leaves the row.
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A missing scope, an empty scope, or a scope whose type is not str is
history_rewrite.
A returned scope that is not room or object is history_rewrite.
A string subclass of a scope is history_rewrite.
A missing room_id is history_rewrite.
None records as NULL.
An empty room_id, or a room_id whose type is not str, is history_rewrite.
A string subclass of a room_id is history_rewrite.
A missing object_id is history_rewrite.
None records as NULL.
An empty object_id, or an object_id whose type is not str, is
history_rewrite.
A string subclass of an object_id is history_rewrite.
A missing store, an empty store, or a store whose type is not str is
history_rewrite.
A returned store that is not plugin_sqlite is history_rewrite.
A returned store of core_schema is history_rewrite.
A string subclass of a store is history_rewrite.
A missing action path, an empty action path, or an action path whose type
is not str is history_rewrite.
A returned action path that is not inspect_execute is history_rewrite.
A returned action path of custom_route is history_rewrite.
A string subclass of an action path is history_rewrite.
A missing manifest, an empty manifest, or a manifest whose type is not str
is history_rewrite.
A returned manifest that is not explicit is history_rewrite.
A returned manifest of implied is history_rewrite.
A string subclass of a manifest is history_rewrite.
early_v3 missing records as true.
The return carries true when the check left it off.
False, or a value that is not a bool, is history_rewrite.
core_schema_edit, custom_route, implied_behavior, or freezes_later missing
records as false.
The return carries false when the check left one off.
True, or a value that is not a bool, is history_rewrite.
The store does not re-check that exactly one of room_id and object_id is set.
The check's parameter name store is the word plugin_sqlite.
It is not this module's store function.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: room_id None, object_id None,
core_schema_edit false, custom_route false, implied_behavior false,
freezes_later false, edits false, joins false, installs false,
holds_sol false, writes_balance false, and routes_sol false.
plugin_id, scope, store, action_path, manifest, and early_v3 have no defaults.
The store passes them through.
edits, joins, installs, holds_sol, writes_balance, routes_sol, and stored
stay off the row.
The check returns each of those false on an accepted reading.
A missing one still records the row.
The return carries that recorded default when the check left it off.
The accepted bit stays off the return.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not install, does not edit a schema, does not freeze a later rule,
and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_practical import (
    ObservationError,
    check_plugin_practical,
)

_TABLE = "live_plugin_practical"
_KIND = "plugin_practical"
_SCOPES = frozenset({"room", "object"})
_STORE = "plugin_sqlite"
_PATH = "inspect_execute"
_MANIFEST = "explicit"
_REQUIRED = ("early_v3",)
_CLOSED = (
    "core_schema_edit",
    "custom_route",
    "implied_behavior",
    "freezes_later",
)
_OFF = (
    "edits",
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
CREATE TABLE IF NOT EXISTS live_plugin_practical (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    room_id TEXT,
    object_id TEXT,
    store TEXT NOT NULL,
    action_path TEXT NOT NULL,
    manifest TEXT NOT NULL,
    early_v3 INTEGER NOT NULL,
    core_schema_edit INTEGER NOT NULL,
    custom_route INTEGER NOT NULL,
    implied_behavior INTEGER NOT NULL,
    freezes_later INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_practical (
    kind,
    plugin_id,
    scope,
    room_id,
    object_id,
    store,
    action_path,
    manifest,
    early_v3,
    core_schema_edit,
    custom_route,
    implied_behavior,
    freezes_later,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    scope,
    room_id,
    object_id,
    store,
    action_path,
    manifest,
    early_v3,
    core_schema_edit,
    custom_route,
    implied_behavior,
    freezes_later,
    accepted,
    readable
FROM live_plugin_practical
WHERE plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_practical table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_practical_no_update",
        """
        CREATE TRIGGER live_plugin_practical_no_update
        BEFORE UPDATE ON live_plugin_practical
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_practical_no_delete",
        """
        CREATE TRIGGER live_plugin_practical_no_delete
        BEFORE DELETE ON live_plugin_practical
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


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _scope(accepted: dict[str, object]) -> str:
    if "scope" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["scope"]
    if type(value) is not str or value not in _SCOPES:
        raise ObservationError("history_rewrite")
    return value


def _optional_id(accepted: dict[str, object], field: str) -> str | None:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _word(accepted: dict[str, object], field: str, expected: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value != expected:
        raise ObservationError("history_rewrite")
    return value


def _true_bit(accepted: dict[str, object], field: str) -> int:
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


def _practical_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _plugin_id(accepted),
        _scope(accepted),
        _optional_id(accepted, "room_id"),
        _optional_id(accepted, "object_id"),
        _word(accepted, "store", _STORE),
        _word(accepted, "action_path", _PATH),
        _word(accepted, "manifest", _MANIFEST),
        *tuple(_true_bit(accepted, field) for field in _REQUIRED),
        *tuple(_false_bit(accepted, field) for field in _CLOSED),
        _accepted_bit(accepted),
        _readable(accepted),
    )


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


_RETURN_TRUE = ("early_v3",)
_RETURN_FALSE = _CLOSED + (
    "edits",
    "joins",
    "installs",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
)


def _fill(accepted: dict[str, object]) -> dict[str, object]:
    if "kind" not in accepted:
        accepted["kind"] = _KIND
    if "readable" not in accepted:
        accepted["readable"] = True
    for name in _RETURN_TRUE:
        if name not in accepted:
            accepted[name] = True
    for name in _RETURN_FALSE:
        if name not in accepted:
            accepted[name] = False
    return accepted


def store_plugin_practical(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    scope: object,
    store: object,
    action_path: object,
    manifest: object,
    early_v3: object,
    room_id: object = None,
    object_id: object = None,
    core_schema_edit: object = False,
    custom_route: object = False,
    implied_behavior: object = False,
    freezes_later: object = False,
    edits: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id does not write again."""
    accepted = check_plugin_practical(
        plugin_id=plugin_id,
        scope=scope,
        store=store,
        action_path=action_path,
        manifest=manifest,
        early_v3=early_v3,
        room_id=room_id,
        object_id=object_id,
        core_schema_edit=core_schema_edit,
        custom_route=custom_route,
        implied_behavior=implied_behavior,
        freezes_later=freezes_later,
        edits=edits,
        joins=joins,
        installs=installs,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _practical_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return _fill(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _fill(accepted)
