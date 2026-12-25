"""Store one live plugin agent-first reading after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin agent-first reading is written only after check_plugin_agent_first
accepts it.
This module does not copy those rules.
The check returns kind plugin_agent_first, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin manifest row.
A missing kind still records the row.
The return carries plugin_agent_first when the check left kind off.
A plain kind of plugin_agent_first is the same row.
A kind that is not plugin_agent_first is history_rewrite.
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
Section 11 is the agent-first rule.
Publishing a schema stays in sprawl_plugin_manifest.py.
This store does not call that module.
One reading is one plugin.
The surface is machine-readable.
Action schemas are inspectable.
Permissions, parameter types, visibility, and availability are explicit.
Those six are true on every row.
A human UI is derived or none.
html and scrape are a scrape and are not this reading.
hidden is a hidden verb and is not this reading.
source means the UI is the source and is not this reading.
scrapes_html, hidden_verb, and ui_first are false on every row.
The check does not scrape, does not grant, does not draw the UI, does not
join, and does not install.
The row records kind, plugin_id, machine_readable, schemas_inspectable,
permissions_explicit, parameter_types_explicit, visibility_explicit,
availability_explicit, human_ui, scrapes_html, hidden_verb, and ui_first,
plus the accepted bit and that the row is readable.
The bools are integers.
machine_readable, schemas_inspectable, permissions_explicit,
parameter_types_explicit, visibility_explicit, and availability_explicit
are true on every row.
scrapes_html, hidden_verb, and ui_first are false on every row.
human_ui is the plain string derived or none.
Uniqueness is plugin_id.
The same plugin id does not write again.
Another plugin id is another row.
plugin_id is never NULL.
human_ui stays on the row and is not the key.
A different human_ui for the same plugin id is history_rewrite and leaves
the row.
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A missing human_ui, an empty human_ui, or a human_ui whose type is not str
is history_rewrite.
A returned human_ui that is not derived or none is history_rewrite.
A returned human_ui of html, scrape, hidden, or source is history_rewrite.
A string subclass of a human_ui is history_rewrite.
A true bit missing records as true.
False, or a value that is not a bool, is history_rewrite.
A false bit missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: scrapes_html false, hidden_verb false,
ui_first false, grants false, joins false, installs false, holds_sol false,
writes_balance false, and routes_sol false.
plugin_id, machine_readable, schemas_inspectable, permissions_explicit,
parameter_types_explicit, visibility_explicit, availability_explicit, and
human_ui have no defaults.
The store passes them through.
grants, joins, installs, holds_sol, writes_balance, routes_sol, and stored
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
It does not scrape, does not grant, does not draw the UI, does not install,
and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_agent_first import (
    ObservationError,
    check_plugin_agent_first,
)

_TABLE = "live_plugin_agent_first"
_KIND = "plugin_agent_first"
_UIS = frozenset({"derived", "none"})
_REQUIRED = (
    "machine_readable",
    "schemas_inspectable",
    "permissions_explicit",
    "parameter_types_explicit",
    "visibility_explicit",
    "availability_explicit",
)
_CLOSED = (
    "scrapes_html",
    "hidden_verb",
    "ui_first",
)
_OFF = (
    "grants",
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
CREATE TABLE IF NOT EXISTS live_plugin_agent_first (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    machine_readable INTEGER NOT NULL,
    schemas_inspectable INTEGER NOT NULL,
    permissions_explicit INTEGER NOT NULL,
    parameter_types_explicit INTEGER NOT NULL,
    visibility_explicit INTEGER NOT NULL,
    availability_explicit INTEGER NOT NULL,
    human_ui TEXT NOT NULL,
    scrapes_html INTEGER NOT NULL,
    hidden_verb INTEGER NOT NULL,
    ui_first INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_agent_first (
    kind,
    plugin_id,
    machine_readable,
    schemas_inspectable,
    permissions_explicit,
    parameter_types_explicit,
    visibility_explicit,
    availability_explicit,
    human_ui,
    scrapes_html,
    hidden_verb,
    ui_first,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    machine_readable,
    schemas_inspectable,
    permissions_explicit,
    parameter_types_explicit,
    visibility_explicit,
    availability_explicit,
    human_ui,
    scrapes_html,
    hidden_verb,
    ui_first,
    accepted,
    readable
FROM live_plugin_agent_first
WHERE plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_agent_first table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_agent_first_no_update",
        """
        CREATE TRIGGER live_plugin_agent_first_no_update
        BEFORE UPDATE ON live_plugin_agent_first
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_agent_first_no_delete",
        """
        CREATE TRIGGER live_plugin_agent_first_no_delete
        BEFORE DELETE ON live_plugin_agent_first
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


def _human_ui(accepted: dict[str, object]) -> str:
    if "human_ui" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["human_ui"]
    if type(value) is not str or value not in _UIS:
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


def _agent_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _plugin_id(accepted),
        *tuple(_true_bit(accepted, field) for field in _REQUIRED),
        _human_ui(accepted),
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


_RETURN_FALSE = (
    "grants",
    "joins",
    "installs",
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
    for name in _CLOSED:
        if name not in accepted:
            accepted[name] = False
    for name in _RETURN_FALSE:
        if name not in accepted:
            accepted[name] = False
    return accepted


def store_plugin_agent_first(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    machine_readable: object,
    schemas_inspectable: object,
    permissions_explicit: object,
    parameter_types_explicit: object,
    visibility_explicit: object,
    availability_explicit: object,
    human_ui: object,
    scrapes_html: object = False,
    hidden_verb: object = False,
    ui_first: object = False,
    grants: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id does not write again."""
    accepted = check_plugin_agent_first(
        plugin_id=plugin_id,
        machine_readable=machine_readable,
        schemas_inspectable=schemas_inspectable,
        permissions_explicit=permissions_explicit,
        parameter_types_explicit=parameter_types_explicit,
        visibility_explicit=visibility_explicit,
        availability_explicit=availability_explicit,
        human_ui=human_ui,
        scrapes_html=scrapes_html,
        hidden_verb=hidden_verb,
        ui_first=ui_first,
        grants=grants,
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
    key = _agent_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return _fill(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _fill(accepted)
