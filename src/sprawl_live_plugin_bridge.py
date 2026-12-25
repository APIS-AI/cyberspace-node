"""Store one live plugin bridge reading after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin bridge reading is written only after check_plugin_bridge accepts it.
This module does not copy those rules.
The check returns kind plugin_bridge, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin topology view row.
A missing kind still records the row.
The return carries plugin_bridge when the check left kind off.
A plain kind of plugin_bridge is the same row.
A kind that is not plugin_bridge is history_rewrite.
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
The check has no node id and no user id.
This store does not add either one.
Section 5 is the reference host bridge.
Trust stays in sprawl_plugin_trust.py.
This store does not call that module.
One reading is one plugin.
The path is the plain string subprocess_stdio.
isolated, json_envelopes, narrow, host_owns, and plugin_owns are true on
every row.
The process is isolated.
The envelopes are JSON, and the bridge is narrow.
The host owns the sandbox, permission gating, signal routing, and action
execution.
The plugin owns its logic, its local state, and its behavior inside the
granted surface.
The check does not open a process and does not join.
The row records kind, plugin_id, path, isolated, json_envelopes, narrow,
host_owns, and plugin_owns, plus the accepted bit and that the row is
readable.
The bools are integers.
path is subprocess_stdio on every row.
Uniqueness is plugin_id.
The same plugin id does not write again.
Another plugin id is another row.
plugin_id is never NULL.
path stays on the row and is not the key.
A different path for the same plugin id is history_rewrite and leaves the
row.
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A missing path, an empty path, or a path whose type is not str is
history_rewrite.
A returned path that is not subprocess_stdio is history_rewrite.
A string subclass of a path is history_rewrite.
isolated, json_envelopes, narrow, host_owns, or plugin_owns missing records
as true.
False, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store does not split the shared codes.
host_owns false and a true plugin_creates_sandbox, plugin_gates,
plugin_routes, or plugin_executes all use host_owns.
plugin_owns false and a true host_owns_logic or host_owns_state all use
plugin_owns.
The store keeps the check's defaults: opens false, plugin_creates_sandbox
false, plugin_gates false, plugin_routes false, plugin_executes false,
host_owns_logic false, host_owns_state false, joins false, holds_sol false,
writes_balance false, and routes_sol false.
plugin_id, path, isolated, json_envelopes, narrow, host_owns, and
plugin_owns have no defaults.
The store passes them through.
opens, plugin_creates_sandbox, plugin_gates, plugin_routes, plugin_executes,
host_owns_logic, host_owns_state, joins, holds_sol, writes_balance,
routes_sol, and stored stay off the row.
The check returns opens, joins, holds_sol, writes_balance, routes_sol, and
stored false on an accepted reading.
It does not return plugin_creates_sandbox, plugin_gates, plugin_routes,
plugin_executes, host_owns_logic, or host_owns_state.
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
It does not open a process and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_bridge import (
    ObservationError,
    check_plugin_bridge,
)

_TABLE = "live_plugin_bridge"
_KIND = "plugin_bridge"
_PATH = "subprocess_stdio"
_REQUIRED = (
    "isolated",
    "json_envelopes",
    "narrow",
    "host_owns",
    "plugin_owns",
)
_OFF = (
    "opens",
    "plugin_creates_sandbox",
    "plugin_gates",
    "plugin_routes",
    "plugin_executes",
    "host_owns_logic",
    "host_owns_state",
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_bridge (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    path TEXT NOT NULL,
    isolated INTEGER NOT NULL,
    json_envelopes INTEGER NOT NULL,
    narrow INTEGER NOT NULL,
    host_owns INTEGER NOT NULL,
    plugin_owns INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_bridge (
    kind,
    plugin_id,
    path,
    isolated,
    json_envelopes,
    narrow,
    host_owns,
    plugin_owns,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    path,
    isolated,
    json_envelopes,
    narrow,
    host_owns,
    plugin_owns,
    accepted,
    readable
FROM live_plugin_bridge
WHERE plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_bridge table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_bridge_no_update",
        """
        CREATE TRIGGER live_plugin_bridge_no_update
        BEFORE UPDATE ON live_plugin_bridge
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_bridge_no_delete",
        """
        CREATE TRIGGER live_plugin_bridge_no_delete
        BEFORE DELETE ON live_plugin_bridge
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


def _path(accepted: dict[str, object]) -> str:
    if "path" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["path"]
    if type(value) is not str or value != _PATH:
        raise ObservationError("history_rewrite")
    return value


def _true_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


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


def _bridge_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _plugin_id(accepted),
        _path(accepted),
        *tuple(_true_bit(accepted, field) for field in _REQUIRED),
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
    "opens",
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)


def _fill(accepted: dict[str, object]) -> dict[str, object]:
    if "kind" not in accepted:
        accepted["kind"] = _KIND
    if "readable" not in accepted:
        accepted["readable"] = True
    if "stored" not in accepted:
        accepted["stored"] = False
    for name in _REQUIRED:
        if name not in accepted:
            accepted[name] = True
    for name in _RETURN_FALSE:
        if name not in accepted:
            accepted[name] = False
    return accepted


def store_plugin_bridge(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    path: object,
    isolated: object,
    json_envelopes: object,
    narrow: object,
    host_owns: object,
    plugin_owns: object,
    opens: object = False,
    plugin_creates_sandbox: object = False,
    plugin_gates: object = False,
    plugin_routes: object = False,
    plugin_executes: object = False,
    host_owns_logic: object = False,
    host_owns_state: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id does not write again."""
    accepted = check_plugin_bridge(
        plugin_id=plugin_id,
        path=path,
        isolated=isolated,
        json_envelopes=json_envelopes,
        narrow=narrow,
        host_owns=host_owns,
        plugin_owns=plugin_owns,
        opens=opens,
        plugin_creates_sandbox=plugin_creates_sandbox,
        plugin_gates=plugin_gates,
        plugin_routes=plugin_routes,
        plugin_executes=plugin_executes,
        host_owns_logic=host_owns_logic,
        host_owns_state=host_owns_state,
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
    key = _bridge_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return _fill(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _fill(accepted)
