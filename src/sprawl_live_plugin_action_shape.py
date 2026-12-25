"""Store one live plugin action shape after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin action shape is written only after check_plugin_action_shape
accepts it.
This module does not copy those rules.
The check returns kind plugin_action_shape, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin action table row.
The check has an action id.
That is the row.
This store does not add a plugin id, a node id, or a user id.
This store does not keep the params.
It does not read a target object or an arguments object.
It does not call check_plugin_action_table.
That reading is already stored.
It is not this shape.
It does not call check_plugin_delegation.
That reading is the next check.
One reading is one action id.
Uniqueness is action_id.
The same action id does not write again.
Another action id is another row.
A primary key on action_id is fine.
action_id is never NULL and never empty.
permission_id, scope, delegable, reads_target, and reads_arguments stay on
the row and are not the key.
A different one of those for the same action id is history_rewrite and leaves
the row.
delegable is not fixed.
A missing delegable is history_rewrite.
A value that is not a bool is history_rewrite.
reads_target is false on every row.
reads_arguments is false on every row.
A missing one records as false.
True, or a value that is not a bool, is history_rewrite.
The params, the session plugin id, the session identity id, the session
participant id, and the session profile id stay off the row.
fields and errors stay off the row.
Those belong to the action table row.
executed, joins, holds_sol, writes_balance, routes_sol, and stored stay off
the row.
The check returns executed, joins, reads_target, reads_arguments, holds_sol,
writes_balance, routes_sol, and stored on an accepted reading.
It does not return the params or a session id.
reads_target is false and stays on the row.
reads_arguments is false and stays on the row.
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
    check_plugin_action_shape,
)

_TABLE = "live_plugin_action_shape"
_KIND = "plugin_action_shape"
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
CREATE TABLE IF NOT EXISTS live_plugin_action_shape (
    kind TEXT NOT NULL,
    action_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    delegable INTEGER NOT NULL,
    reads_target INTEGER NOT NULL,
    reads_arguments INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (action_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_action_shape (
    kind,
    action_id,
    permission_id,
    scope,
    delegable,
    reads_target,
    reads_arguments,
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
    reads_target,
    reads_arguments,
    accepted,
    readable
FROM live_plugin_action_shape
WHERE action_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_action_shape table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_action_shape_no_update",
        """
        CREATE TRIGGER live_plugin_action_shape_no_update
        BEFORE UPDATE ON live_plugin_action_shape
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_action_shape_no_delete",
        """
        CREATE TRIGGER live_plugin_action_shape_no_delete
        BEFORE DELETE ON live_plugin_action_shape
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


def _shape_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _action_id(accepted),
        _plain(accepted, "permission_id"),
        _plain(accepted, "scope"),
        _delegable(accepted),
        _false_bit(accepted, "reads_target"),
        _false_bit(accepted, "reads_arguments"),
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


def store_plugin_action_shape(
    conn: sqlite3.Connection,
    *,
    action_id: object,
    params: object,
    session_plugin_id: object,
    session_identity_id: object = "",
    session_participant_id: object = "",
    session_profile_id: object = "",
    reads_target: object = False,
    reads_arguments: object = False,
    executes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same action id does not write again."""
    accepted = check_plugin_action_shape(
        action_id=action_id,
        params=params,
        session_plugin_id=session_plugin_id,
        session_identity_id=session_identity_id,
        session_participant_id=session_participant_id,
        session_profile_id=session_profile_id,
        reads_target=reads_target,
        reads_arguments=reads_arguments,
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
    key = _shape_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
