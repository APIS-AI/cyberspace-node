"""Store one live plugin allowance after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin allowance is written only after check_plugin_may accepts it.
This module does not copy those rules.
The check returns kind plugin_may, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin code share row.
A missing kind still records the row.
A plain kind of plugin_may is the same row.
A kind that is not plugin may returns without a write.
A kind that is a string subclass of plugin_may is history_rewrite.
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
Section 3 is one act a normal plugin may take.
One reading names one act.
The acts are manifest, object_kind, item_class, item_addition,
control_surface, room, object, channel, position, relay, render,
client_command, client_view, subscribe, and local_data.
An item class and an added definition do not replace the class and do
not destroy instances.
A service token is not a balance.
A plugin does not get a balance from the node.
A SOL payment is the fee program.
The item reading stays in sprawl_plugin_item_definition.py.
Local data stays in sprawl_plugin_local_storage.py.
The check does not perform the act.
The row records plugin_id, act, replaces_class, destroys_instances,
gets_balance, and pays, plus the accepted bit and that the row is readable.
The bools are integers.
replaces_class, destroys_instances, gets_balance, and pays are false on
every row.
Uniqueness is plugin_id and act.
The same pair does not write again.
Another act is another row.
Another plugin id is another row.
Neither is NULL.
The four bools stay on the row and are not the key.
A different one of those for the same pair is history_rewrite and leaves
the row.
A missing plugin id is history_rewrite.
A plugin id that is not a plain non-empty string is history_rewrite.
A returned plugin id that is a string subclass is history_rewrite.
A missing act is history_rewrite.
An act that is not the plain string of one of the fifteen is history_rewrite.
A returned act that is a string subclass is history_rewrite.
replaces_class, destroys_instances, gets_balance, or pays missing records
as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
An empty plugin id, or a plugin id whose type is not str, is
plugin_id_missing.
That is checked first.
An empty act, or an act whose type is not str, is bad_act.
A string subclass of an act is bad_act.
That is checked before the refused names.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults, including replaces_class false,
destroys_instances false, gets_balance false, pays false, performs false,
joins false, and installs false.
performs, joins, installs, holds_sol, writes_balance, routes_sol, and
stored stay off the row.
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
It does not perform the act, does not install, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_may import (
    ObservationError,
    check_plugin_may,
)

_TABLE = "live_plugin_may"
_KIND = "plugin_may"
_ACTS = frozenset(
    {
        "manifest",
        "object_kind",
        "item_class",
        "item_addition",
        "control_surface",
        "room",
        "object",
        "channel",
        "position",
        "relay",
        "render",
        "client_command",
        "client_view",
        "subscribe",
        "local_data",
    }
)
_CLOSED = (
    "replaces_class",
    "destroys_instances",
    "gets_balance",
    "pays",
)
_OFF = (
    "performs",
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
CREATE TABLE IF NOT EXISTS live_plugin_may (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    act TEXT NOT NULL,
    replaces_class INTEGER NOT NULL,
    destroys_instances INTEGER NOT NULL,
    gets_balance INTEGER NOT NULL,
    pays INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id, act)
)
"""

_INSERT = """
INSERT INTO live_plugin_may (
    kind,
    plugin_id,
    act,
    replaces_class,
    destroys_instances,
    gets_balance,
    pays,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    act,
    replaces_class,
    destroys_instances,
    gets_balance,
    pays,
    accepted,
    readable
FROM live_plugin_may
WHERE plugin_id = ? AND act = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_may table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_may_no_update",
        """
        CREATE TRIGGER live_plugin_may_no_update
        BEFORE UPDATE ON live_plugin_may
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_may_no_delete",
        """
        CREATE TRIGGER live_plugin_may_no_delete
        BEFORE DELETE ON live_plugin_may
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


def _act(accepted: dict[str, object]) -> str:
    if "act" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["act"]
    if type(value) is not str or value not in _ACTS:
        raise ObservationError("history_rewrite")
    return value


def _closed(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _may_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    plugin_id = _plugin_id(accepted)
    act = _act(accepted)
    closed = tuple(_closed(accepted, field) for field in _CLOSED)
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    return (kind, plugin_id, act, *closed, 1, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_may(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    act: object,
    replaces_class: object = False,
    destroys_instances: object = False,
    gets_balance: object = False,
    pays: object = False,
    performs: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id and act do not write again."""
    accepted = check_plugin_may(
        plugin_id=plugin_id,
        act=act,
        replaces_class=replaces_class,
        destroys_instances=destroys_instances,
        gets_balance=gets_balance,
        pays=pays,
        performs=performs,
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
    key = _may_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
