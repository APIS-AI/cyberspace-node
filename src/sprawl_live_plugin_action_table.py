"""Store one live plugin action table row after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin action table row is written only after check_plugin_action_table
accepts it.
This module does not copy those rules.
The check returns kind plugin_action_table, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin host summary row.
The check has an action id.
That is the row.
This store does not add a plugin id, a node id, or a user id.
This store does not run the action.
It does not call check_plugin_action_shape.
That reading is the next check.
It is not this row.
It does not call check_plugin_host_summary.
That reading is already stored.
One reading is one action id.
Uniqueness is action_id.
The same action id does not write again.
Another action id is another row.
A primary key on action_id is fine.
action_id is never NULL and never empty.
permission_id, scope, delegable, fields, and errors stay on the row and are
not the key.
A different one of those for the same action id is history_rewrite and leaves
the row.
delegable is not fixed.
A missing delegable is history_rewrite.
A value that is not a bool is history_rewrite.
fields on the row is one line per declared field, in the check's order, with
no trailing newline.
A line is the field name, a space, and the accepted types in order separated
by spaces.
errors on the row is the error codes in the check's order, joined by a
newline, with no trailing newline.
The tuples stay off the row.
The text is the row.
An empty fields tuple or an empty errors tuple is history_rewrite.
A tuple subclass is history_rewrite.
A name, a type, or an error code whose type is not str, or that is empty, or
that has a space or a newline, is history_rewrite.
executed, joins, holds_sol, writes_balance, routes_sol, and stored stay off
the row.
The check returns executed, joins, fields, errors, holds_sol, writes_balance,
routes_sol, and stored on an accepted reading.
executed is false and stays off the row.
joins is false and stays off the row.
A missing holds_sol, writes_balance, routes_sol, or stored still records
the row.
One of those that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
A false executed flag still records the row and stays off it.
A false joins flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not run the action and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_action_table import (
    ObservationError,
    check_plugin_action_table,
)

_TABLE = "live_plugin_action_table"
_KIND = "plugin_action_table"
_ACTIONS = frozenset(
    {
        "room.allow_join",
        "room.deny_join",
        "user.datastream.request",
        "user.datastream.list",
        "user.datastream.revoke",
        "global.message.send",
        "global.message.list",
        "network.fetch",
        "files.read",
        "files.write",
        "files.list",
        "artifacts.list",
        "sound.publish",
    }
)
_OFF = (
    "executed",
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
CREATE TABLE IF NOT EXISTS live_plugin_action_table (
    kind TEXT NOT NULL,
    action_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    delegable INTEGER NOT NULL,
    fields TEXT NOT NULL,
    errors TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (action_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_action_table (
    kind,
    action_id,
    permission_id,
    scope,
    delegable,
    fields,
    errors,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    action_id,
    permission_id,
    scope,
    delegable,
    fields,
    errors,
    accepted,
    readable
FROM live_plugin_action_table
WHERE action_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_action_table table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_action_table_no_update",
        """
        CREATE TRIGGER live_plugin_action_table_no_update
        BEFORE UPDATE ON live_plugin_action_table
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_action_table_no_delete",
        """
        CREATE TRIGGER live_plugin_action_table_no_delete
        BEFORE DELETE ON live_plugin_action_table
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


def _action_id(accepted: dict[str, object]) -> str:
    if "action_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["action_id"]
    if (
        type(value) is not str
        or value == ""
        or value.strip() != value
        or value not in _ACTIONS
    ):
        raise ObservationError("history_rewrite")
    return value


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if (
        type(value) is not str
        or value == ""
        or value.strip() != value
        or " " in value
        or "\n" in value
    ):
        raise ObservationError("history_rewrite")
    return value


def _delegable(accepted: dict[str, object]) -> int:
    if "delegable" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["delegable"]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _token(value: object) -> str:
    if (
        type(value) is not str
        or value == ""
        or value.strip() != value
        or " " in value
        or "\n" in value
    ):
        raise ObservationError("history_rewrite")
    return value


def _fields_text(accepted: dict[str, object]) -> str:
    if "fields" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["fields"]
    if type(value) is not tuple or len(value) == 0:
        raise ObservationError("history_rewrite")
    lines: list[str] = []
    for entry in value:
        if type(entry) is not tuple or len(entry) != 2:
            raise ObservationError("history_rewrite")
        name, kinds = entry
        if type(kinds) is not tuple or len(kinds) == 0:
            raise ObservationError("history_rewrite")
        types = " ".join(_token(kind) for kind in kinds)
        lines.append(_token(name) + " " + types)
    return "\n".join(lines)


def _errors_text(accepted: dict[str, object]) -> str:
    if "errors" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["errors"]
    if type(value) is not tuple or len(value) == 0:
        raise ObservationError("history_rewrite")
    return "\n".join(_token(code) for code in value)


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


def _table_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _action_id(accepted),
        _plain(accepted, "permission_id"),
        _plain(accepted, "scope"),
        _delegable(accepted),
        _fields_text(accepted),
        _errors_text(accepted),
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


def store_plugin_action_table(
    conn: sqlite3.Connection,
    *,
    action_id: object,
    executes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same action id does not write again."""
    accepted = check_plugin_action_table(
        action_id=action_id,
        executes=executes,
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
    key = _table_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
