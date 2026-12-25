"""Store one live plugin decision after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin decision is written only after check_plugin_decision accepts it.
This module does not copy those rules.
The check returns kind plugin_decision, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin transport row.
A missing kind still records the row.
The return carries plugin_decision when the check left kind off.
A plain kind of plugin_decision is the same row.
A kind that is not plugin_decision is history_rewrite.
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
Section 14 is the decision test for one plugin idea.
Building the plugin stays off this store.
Promoting a primitive stays in sprawl_plugin_promotion.py.
This store does not call that module.
One reading is one plugin.
Three answers decide it.
uses_existing, plugin_owned_store, and inspectable_actions are the bools
the check returned.
needs_kernel_persistence and needs_kernel_enforcement are the bools the
check returned.
Yes to all three, with neither kernel need, is a normal plugin.
normal_plugin is true and kernel_proposal is false.
The surface is one plain word from room, object, channel, position,
manifest, permission, and client_view.
primitive is None.
A no because it needs new kernel persistence or enforcement is not just a
plugin.
normal_plugin is false and kernel_proposal is true.
primitive is the plain string the check returned.
When uses_existing is true the surface is one of those seven words.
When uses_existing is false the surface is None.
The check does not build the plugin and does not promote the primitive.
The row records kind, plugin_id, surface, uses_existing,
plugin_owned_store, inspectable_actions, needs_kernel_persistence,
needs_kernel_enforcement, normal_plugin, kernel_proposal, and primitive,
plus the accepted bit and that the row is readable.
The bools are integers.
surface is NULL when the check returned None.
primitive is NULL when the check returned None.
Uniqueness is plugin_id.
The same plugin id does not write again.
Another plugin id is another row.
plugin_id is never NULL.
surface and primitive stay on the row and are not the key.
A different surface, a different primitive, or a different decision bool
for the same plugin id is history_rewrite and leaves the row.
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A missing surface is history_rewrite.
None records as NULL.
A surface whose type is not str, or that is empty, or that is not one of
those seven words, is history_rewrite.
A string subclass of a surface is history_rewrite.
A missing primitive is history_rewrite.
None records as NULL.
A primitive whose type is not str, or that is empty, is history_rewrite.
A primitive that is one of those seven words is history_rewrite.
A primitive of plugin, just_a_plugin, or just a plugin is history_rewrite.
A string subclass of a primitive is history_rewrite.
A decision bool missing is history_rewrite.
A value that is not a bool is history_rewrite.
The store does not re-decide the three answers.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: surface None, primitive None,
builds false, promotes false, joins false, installs false, holds_sol false,
writes_balance false, and routes_sol false.
plugin_id, uses_existing, plugin_owned_store, inspectable_actions,
needs_kernel_persistence, needs_kernel_enforcement, and normal_plugin have
no defaults.
The store passes them through.
builds, promotes, joins, installs, holds_sol, writes_balance, routes_sol,
and stored stay off the row.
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
It does not build, does not promote, does not install, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_decision import (
    ObservationError,
    check_plugin_decision,
)

_TABLE = "live_plugin_decision"
_KIND = "plugin_decision"
_SURFACES = frozenset(
    {
        "room",
        "object",
        "channel",
        "position",
        "manifest",
        "permission",
        "client_view",
    }
)
_DISGUISE = frozenset({"plugin", "just_a_plugin", "just a plugin"})
_BOOLS = (
    "uses_existing",
    "plugin_owned_store",
    "inspectable_actions",
    "needs_kernel_persistence",
    "needs_kernel_enforcement",
    "normal_plugin",
    "kernel_proposal",
)
_OFF = (
    "builds",
    "promotes",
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
CREATE TABLE IF NOT EXISTS live_plugin_decision (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    surface TEXT,
    uses_existing INTEGER NOT NULL,
    plugin_owned_store INTEGER NOT NULL,
    inspectable_actions INTEGER NOT NULL,
    needs_kernel_persistence INTEGER NOT NULL,
    needs_kernel_enforcement INTEGER NOT NULL,
    normal_plugin INTEGER NOT NULL,
    kernel_proposal INTEGER NOT NULL,
    primitive TEXT,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_decision (
    kind,
    plugin_id,
    surface,
    uses_existing,
    plugin_owned_store,
    inspectable_actions,
    needs_kernel_persistence,
    needs_kernel_enforcement,
    normal_plugin,
    kernel_proposal,
    primitive,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    surface,
    uses_existing,
    plugin_owned_store,
    inspectable_actions,
    needs_kernel_persistence,
    needs_kernel_enforcement,
    normal_plugin,
    kernel_proposal,
    primitive,
    accepted,
    readable
FROM live_plugin_decision
WHERE plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_decision table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_decision_no_update",
        """
        CREATE TRIGGER live_plugin_decision_no_update
        BEFORE UPDATE ON live_plugin_decision
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_decision_no_delete",
        """
        CREATE TRIGGER live_plugin_decision_no_delete
        BEFORE DELETE ON live_plugin_decision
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


def _surface(accepted: dict[str, object]) -> str | None:
    if "surface" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["surface"]
    if value is None:
        return None
    if type(value) is not str or value not in _SURFACES:
        raise ObservationError("history_rewrite")
    return value


def _primitive(accepted: dict[str, object]) -> str | None:
    if "primitive" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["primitive"]
    if value is None:
        return None
    if type(value) is not str or value == "" or value in _SURFACES:
        raise ObservationError("history_rewrite")
    if value in _DISGUISE:
        raise ObservationError("history_rewrite")
    return value


def _bool_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    if value is True:
        return 1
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


def _decision_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _plugin_id(accepted),
        _surface(accepted),
        *tuple(_bool_bit(accepted, field) for field in _BOOLS),
        _primitive(accepted),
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


_RETURN_FALSE = (
    "builds",
    "promotes",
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
    for name in _RETURN_FALSE:
        if name not in accepted:
            accepted[name] = False
    return accepted


def store_plugin_decision(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    uses_existing: object,
    plugin_owned_store: object,
    inspectable_actions: object,
    needs_kernel_persistence: object,
    needs_kernel_enforcement: object,
    normal_plugin: object,
    surface: object = None,
    primitive: object = None,
    builds: object = False,
    promotes: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id does not write again."""
    accepted = check_plugin_decision(
        plugin_id=plugin_id,
        uses_existing=uses_existing,
        plugin_owned_store=plugin_owned_store,
        inspectable_actions=inspectable_actions,
        needs_kernel_persistence=needs_kernel_persistence,
        needs_kernel_enforcement=needs_kernel_enforcement,
        normal_plugin=normal_plugin,
        surface=surface,
        primitive=primitive,
        builds=builds,
        promotes=promotes,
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
    key = _decision_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return _fill(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _fill(accepted)
