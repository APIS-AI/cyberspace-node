"""Store one live plugin reference after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin reference is written only after check_plugin_reference accepts it.
This module does not copy those rules.
The check returns kind plugin_reference, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin agent-first row.
A missing kind still records the row.
The return carries plugin_reference when the check left kind off.
A plain kind of plugin_reference is the same row.
A kind that is not plugin_reference is history_rewrite.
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
Section 12 is the reference client rule.
A human UI that is derived stays in sprawl_plugin_agent_first.py.
This store does not call that module.
One reading is one plugin.
Controls are the plain string metadata.
The action path is the plain string inspect_execute.
browser_role is the plain string one_rendering on every row.
The check returns that role.
It is not an input.
convenience_view is the bool the check returned.
works_without_browser is true on every row.
only_place is false on every row.
A convenience view is one rendering.
The plugin works without the browser.
browser and html controls are browser-only and are not this reading.
hardcoded controls are a hardcoded client and are not this reading.
A custom_route path is a custom route and is not this reading.
A browser path is browser-only and is not this reading.
The check does not render, does not join, and does not install.
The row records kind, plugin_id, controls, action_path, browser_role,
convenience_view, works_without_browser, and only_place, plus the accepted
bit and that the row is readable.
The bools are integers.
controls is metadata on every row.
action_path is inspect_execute on every row.
browser_role is one_rendering on every row.
works_without_browser is true on every row.
only_place is false on every row.
Uniqueness is plugin_id.
The same plugin id does not write again.
Another plugin id is another row.
plugin_id is never NULL.
convenience_view stays on the row and is not the key.
A different convenience_view for the same plugin id is history_rewrite and
leaves the row.
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A missing controls, an empty controls, or a controls whose type is not str
is history_rewrite.
A returned controls that is not metadata is history_rewrite.
A returned controls of browser, hardcoded, or html is history_rewrite.
A string subclass of controls is history_rewrite.
A missing action path, an empty action path, or an action path whose type
is not str is history_rewrite.
A returned action path that is not inspect_execute is history_rewrite.
A returned action path of custom_route or browser is history_rewrite.
A string subclass of an action path is history_rewrite.
A missing browser_role still records as one_rendering.
The return carries one_rendering when the check left it off.
A browser_role that is not that plain string is history_rewrite.
A string subclass of browser_role is history_rewrite.
convenience_view missing is history_rewrite.
It is the bool the check returned, stored as 0 or 1.
A value that is not a bool is history_rewrite.
works_without_browser missing records as true.
The return carries true when the check left it off.
False, or a value that is not a bool, is history_rewrite.
only_place missing records as false.
The return carries false when the check left it off.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: convenience_view false, only_place
false, renders false, joins false, installs false, holds_sol false,
writes_balance false, and routes_sol false.
plugin_id, controls, action_path, and works_without_browser have no defaults.
The store passes them through.
browser_role is not an input.
renders, joins, installs, holds_sol, writes_balance, routes_sol, and stored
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
It does not render, does not install, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_reference import (
    ObservationError,
    check_plugin_reference,
)

_TABLE = "live_plugin_reference"
_KIND = "plugin_reference"
_CONTROLS = "metadata"
_PATH = "inspect_execute"
_ROLE = "one_rendering"
_OFF = (
    "renders",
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
CREATE TABLE IF NOT EXISTS live_plugin_reference (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    controls TEXT NOT NULL,
    action_path TEXT NOT NULL,
    browser_role TEXT NOT NULL,
    convenience_view INTEGER NOT NULL,
    works_without_browser INTEGER NOT NULL,
    only_place INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_reference (
    kind,
    plugin_id,
    controls,
    action_path,
    browser_role,
    convenience_view,
    works_without_browser,
    only_place,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    controls,
    action_path,
    browser_role,
    convenience_view,
    works_without_browser,
    only_place,
    accepted,
    readable
FROM live_plugin_reference
WHERE plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_reference table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_reference_no_update",
        """
        CREATE TRIGGER live_plugin_reference_no_update
        BEFORE UPDATE ON live_plugin_reference
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_reference_no_delete",
        """
        CREATE TRIGGER live_plugin_reference_no_delete
        BEFORE DELETE ON live_plugin_reference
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


def _fixed(accepted: dict[str, object], field: str, expected: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value != expected:
        raise ObservationError("history_rewrite")
    return expected


def _browser_role(accepted: dict[str, object]) -> str:
    if "browser_role" not in accepted:
        return _ROLE
    value = accepted["browser_role"]
    if type(value) is not str or value != _ROLE:
        raise ObservationError("history_rewrite")
    return _ROLE


def _present_bool(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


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


def _reference_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _plugin_id(accepted),
        _fixed(accepted, "controls", _CONTROLS),
        _fixed(accepted, "action_path", _PATH),
        _browser_role(accepted),
        _present_bool(accepted, "convenience_view"),
        _true_bit(accepted, "works_without_browser"),
        _false_bit(accepted, "only_place"),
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


_RETURN_TRUE = ("works_without_browser",)
_RETURN_FALSE = (
    "only_place",
    "renders",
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
    if "browser_role" not in accepted:
        accepted["browser_role"] = _ROLE
    for name in _RETURN_TRUE:
        if name not in accepted:
            accepted[name] = True
    for name in _RETURN_FALSE:
        if name not in accepted:
            accepted[name] = False
    return accepted


def store_plugin_reference(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    controls: object,
    action_path: object,
    works_without_browser: object,
    convenience_view: object = False,
    only_place: object = False,
    renders: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id does not write again."""
    accepted = check_plugin_reference(
        plugin_id=plugin_id,
        controls=controls,
        action_path=action_path,
        works_without_browser=works_without_browser,
        convenience_view=convenience_view,
        only_place=only_place,
        renders=renders,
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
    key = _reference_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return _fill(accepted)
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _fill(accepted)
