"""Store one live plugin transport reading after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin transport reading is written only after check_plugin_transport
accepts it.
This module does not copy those rules.
The check returns kind plugin_transport, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin reference row.
A missing kind still records the row.
The return carries plugin_transport when the check left kind off.
A plain kind of plugin_transport is the same row.
A kind that is not plugin_transport is history_rewrite.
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
Section 13 is the ordinary plugin transport path.
Forcing a private path stays in sprawl_plugin_boundary.py.
A relay hop stays in sprawl_relay_transport.py.
This store does not call either module.
One reading is one plugin.
The path is the plain string client_node.
ordinary and default_path are true on every row.
plugin_specific, selects_relay, dedicated_relay, and later_layer are false
on every row.
A plugin uses the normal client and node path by default.
Plugin-specific transport, relay selection, and a dedicated relay are a
later platform layer.
An ordinary plugin does not assume them.
A path of plugin_specific is plugin-specific and is not this reading.
A path of relay_selection selects a relay and is not this reading.
A path of dedicated_relay is a dedicated relay and is not this reading.
The check does not open a socket, does not select a relay, does not stand
that layer up, does not join, and does not install.
The row records kind, plugin_id, path, ordinary, default_path,
plugin_specific, selects_relay, dedicated_relay, and later_layer, plus the
accepted bit and that the row is readable.
The bools are integers.
path is client_node on every row.
ordinary and default_path are true on every row.
plugin_specific, selects_relay, dedicated_relay, and later_layer are false
on every row.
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
A returned path that is not client_node is history_rewrite.
A returned path of plugin_specific, relay_selection, or dedicated_relay is
history_rewrite.
A string subclass of a path is history_rewrite.
ordinary or default_path missing records as true.
The return carries true when the check left it off.
False, or a value that is not a bool, is history_rewrite.
plugin_specific, selects_relay, dedicated_relay, or later_layer missing
records as false.
The return carries false when the check left one off.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: plugin_specific false, selects_relay
false, dedicated_relay false, later_layer false, opens false, joins false,
installs false, holds_sol false, writes_balance false, and routes_sol false.
plugin_id, path, ordinary, and default_path have no defaults.
The store passes them through.
opens, joins, installs, holds_sol, writes_balance, routes_sol, and stored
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
It does not open a socket, does not select a relay, does not stand a later
layer up, does not install, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_transport import (
    ObservationError,
    check_plugin_transport,
)

_TABLE = "live_plugin_transport"
_KIND = "plugin_transport"
_PATH = "client_node"
_REQUIRED = (
    "ordinary",
    "default_path",
)
_CLOSED = (
    "plugin_specific",
    "selects_relay",
    "dedicated_relay",
    "later_layer",
)
_OFF = (
    "opens",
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
CREATE TABLE IF NOT EXISTS live_plugin_transport (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    path TEXT NOT NULL,
    ordinary INTEGER NOT NULL,
    default_path INTEGER NOT NULL,
    plugin_specific INTEGER NOT NULL,
    selects_relay INTEGER NOT NULL,
    dedicated_relay INTEGER NOT NULL,
    later_layer INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_transport (
    kind,
    plugin_id,
    path,
    ordinary,
    default_path,
    plugin_specific,
    selects_relay,
    dedicated_relay,
    later_layer,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    path,
    ordinary,
    default_path,
    plugin_specific,
    selects_relay,
    dedicated_relay,
    later_layer,
    accepted,
    readable
FROM live_plugin_transport
WHERE plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_transport table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_transport_no_update",
        """
        CREATE TRIGGER live_plugin_transport_no_update
        BEFORE UPDATE ON live_plugin_transport
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_transport_no_delete",
        """
        CREATE TRIGGER live_plugin_transport_no_delete
        BEFORE DELETE ON live_plugin_transport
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


def _transport_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _plugin_id(accepted),
        _path(accepted),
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


_RETURN_TRUE = _REQUIRED
_RETURN_FALSE = _CLOSED + (
    "opens",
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


def store_plugin_transport(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    path: object,
    ordinary: object,
    default_path: object,
    plugin_specific: object = False,
    selects_relay: object = False,
    dedicated_relay: object = False,
    later_layer: object = False,
    opens: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id does not write again."""
    accepted = check_plugin_transport(
        plugin_id=plugin_id,
        path=path,
        ordinary=ordinary,
        default_path=default_path,
        plugin_specific=plugin_specific,
        selects_relay=selects_relay,
        dedicated_relay=dedicated_relay,
        later_layer=later_layer,
        opens=opens,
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
    key = _transport_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return _fill(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _fill(accepted)
