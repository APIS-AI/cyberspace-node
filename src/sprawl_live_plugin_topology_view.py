"""Store one live plugin topology view after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin topology view is written only after check_plugin_topology_view
accepts it.
This module does not copy those rules.
The check returns kind plugin_topology_view, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin practical row.
A missing kind still records the row.
The return carries plugin_topology_view when the check left kind off.
A plain kind of plugin_topology_view is the same row.
A kind that is not plugin_topology_view is history_rewrite.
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
Section 4.7 is one topology field a plugin may see.
Trust stays in sprawl_plugin_trust.py.
This store does not call that module.
One reading is one plugin.
The field is one plain string from the nine-word set.
through_host and permission_checked are true on every row.
authority and collects_fee are false on every row.
Seeing the field grants no authority.
A portal fee is a field.
It is not collected.
The check does not read the world and does not join.
The row records kind, plugin_id, field, through_host, permission_checked,
authority, and collects_fee, plus the accepted bit and that the row is
readable.
The bools are integers.
Uniqueness is plugin_id.
The same plugin id does not write again.
Another plugin id is another row.
plugin_id is never NULL.
field stays on the row and is not the key.
A different field for the same plugin id is history_rewrite and leaves the
row.
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A missing field, an empty field, or a field whose type is not str is
history_rewrite.
A returned field that is not one of the nine words is history_rewrite.
A string subclass of a field is history_rewrite.
through_host or permission_checked missing records as true.
The return carries true when the check left it off.
False, or a value that is not a bool, is history_rewrite.
authority or collects_fee missing records as false.
The return carries false when the check left one off.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: bypass false, authority false,
collects_fee false, reads false, joins false, holds_sol false,
writes_balance false, and routes_sol false.
plugin_id, field, through_host, and permission_checked have no defaults.
The store passes them through.
bypass, reads, joins, holds_sol, writes_balance, routes_sol, and stored
stay off the row.
The check returns reads, joins, holds_sol, writes_balance, routes_sol, and
stored false on an accepted reading.
It does not return bypass.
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
It does not read the world, does not grant authority, does not collect a fee,
and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_topology_view import (
    ObservationError,
    check_plugin_topology_view,
)

_TABLE = "live_plugin_topology_view"
_KIND = "plugin_topology_view"
_FIELDS = frozenset(
    {
        "room_geometry",
        "zone_membership",
        "portal_placement",
        "portal_visibility",
        "portal_access",
        "portal_cooldown",
        "portal_capacity",
        "portal_fee",
        "portal_fail_state",
    }
)
_REQUIRED = (
    "through_host",
    "permission_checked",
)
_CLOSED = (
    "authority",
    "collects_fee",
)
_OFF = (
    "bypass",
    "reads",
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
CREATE TABLE IF NOT EXISTS live_plugin_topology_view (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    field TEXT NOT NULL,
    through_host INTEGER NOT NULL,
    permission_checked INTEGER NOT NULL,
    authority INTEGER NOT NULL,
    collects_fee INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_topology_view (
    kind,
    plugin_id,
    field,
    through_host,
    permission_checked,
    authority,
    collects_fee,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    field,
    through_host,
    permission_checked,
    authority,
    collects_fee,
    accepted,
    readable
FROM live_plugin_topology_view
WHERE plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_topology_view table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_topology_view_no_update",
        """
        CREATE TRIGGER live_plugin_topology_view_no_update
        BEFORE UPDATE ON live_plugin_topology_view
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_topology_view_no_delete",
        """
        CREATE TRIGGER live_plugin_topology_view_no_delete
        BEFORE DELETE ON live_plugin_topology_view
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


def _field(accepted: dict[str, object]) -> str:
    if "field" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["field"]
    if type(value) is not str or value not in _FIELDS:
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


def _topology_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _plugin_id(accepted),
        _field(accepted),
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
    "reads",
    "joins",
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


def store_plugin_topology_view(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    field: object,
    through_host: object,
    permission_checked: object,
    bypass: object = False,
    authority: object = False,
    collects_fee: object = False,
    reads: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id does not write again."""
    accepted = check_plugin_topology_view(
        plugin_id=plugin_id,
        field=field,
        through_host=through_host,
        permission_checked=permission_checked,
        bypass=bypass,
        authority=authority,
        collects_fee=collects_fee,
        reads=reads,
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
    key = _topology_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return _fill(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _fill(accepted)
