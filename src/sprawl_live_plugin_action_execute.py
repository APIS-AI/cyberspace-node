"""Store one live plugin action execute after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin action execute is written only after check_plugin_action_execute
accepts it.
This module does not copy those rules.
The check returns kind plugin_action_execute, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin inspect row.
The check has an action id, a target, arguments, and a request id.
The row is action_id and target_keys.
This store does not add a node id or a user id.
The target's named values, the argument values, and the request id stay off
the row.
This store does not execute the action.
It does not call sprawl_plugin_host_action.py.
The two bouncer names stay there.
This row does not limit an action id to room.deny_join or room.allow_join.
It does not catalog the target keys.
One reading is one action and one set of target keys.
Uniqueness is action_id and target_keys.
The same pair does not write again.
Another set of target keys is another row.
Another action is another row.
Neither is ever NULL.
arguments_present, async_allowed, correlated, executed, and final stay on
the row and are not the key.
A different one of those for the same pair is history_rewrite and leaves
the row.
target_keys on the row is the sorted key names joined by a newline, with no
trailing newline.
One key has no newline.
The named values stay off the row.
arguments_present is true on every row.
An empty arguments object is still present.
async_allowed is true.
correlated is true.
A request id of one space is still correlated, and that id stays off the row.
executed is false.
final is false.
A missing target, target None, is target_missing and writes nothing.
An empty target is bad_target and writes nothing.
Immediate finality, assumes_final true, is not_final and writes nothing.
may_be_async false is must_be_sync and writes nothing.
The check does not execute.
This store does not execute.
It does not join.
The row records kind, action_id, target_keys, arguments_present,
async_allowed, correlated, executed, and final, plus the accepted bit and
that the row is readable.
The bools are integers.
action_id and target_keys are text and are never empty.
A missing kind still records the row.
A plain kind of plugin_action_execute is the same row.
A kind that is not plugin_action_execute is history_rewrite.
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
A missing action id, an empty action id, or an action id whose type is not
str is history_rewrite.
A string subclass of an action id is history_rewrite.
A missing target_keys is history_rewrite.
A present target_keys whose type is not tuple is history_rewrite.
A tuple subclass is history_rewrite.
An empty tuple is history_rewrite.
A tuple that is not sorted is history_rewrite.
A key whose type is not str, or that is empty, is history_rewrite.
A string subclass of a key is history_rewrite.
The row stores the newline text, not the tuple.
arguments_present missing records as true.
False, or a value that is not a bool, is history_rewrite.
async_allowed missing records as true.
False, or a value that is not a bool, is history_rewrite.
correlated missing records as true.
False, or a value that is not a bool, is history_rewrite.
executed missing records as false.
True, or a value that is not a bool, is history_rewrite.
final missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str, type is dict, and type is bool.
A string subclass is not a string.
A dict subclass is not a dict.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: may_be_async true, assumes_final false,
executes false, joins false, stores false, holds_sol false,
writes_balance false, and routes_sol false.
action_id, target, arguments, and request_id have no defaults.
The store passes them through.
may_be_async, assumes_final, executes, joins, stores, holds_sol,
writes_balance, routes_sol, and stored stay off the row.
The target's named values, the argument values, and the request id stay off
the row.
The check returns joins, executed, final, async_allowed, correlated,
arguments_present, holds_sol, writes_balance, routes_sol, and stored on an
accepted reading.
It does not return may_be_async, assumes_final, executes, or stores.
executed is false and stays on the row.
final is false and stays on the row.
arguments_present, async_allowed, and correlated are true and stay on the row.
A missing joins, holds_sol, writes_balance, routes_sol, or stored still
records the row.
One of those that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not execute and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_action_execute import (
    ObservationError,
    check_plugin_action_execute,
)

_TABLE = "live_plugin_action_execute"
_KIND = "plugin_action_execute"
_OFF = (
    "may_be_async",
    "assumes_final",
    "executes",
    "joins",
    "stores",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_action_execute (
    kind TEXT NOT NULL,
    action_id TEXT NOT NULL,
    target_keys TEXT NOT NULL,
    arguments_present INTEGER NOT NULL,
    async_allowed INTEGER NOT NULL,
    correlated INTEGER NOT NULL,
    executed INTEGER NOT NULL,
    final INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (action_id, target_keys)
)
"""

_INSERT = """
INSERT INTO live_plugin_action_execute (
    kind,
    action_id,
    target_keys,
    arguments_present,
    async_allowed,
    correlated,
    executed,
    final,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    action_id,
    target_keys,
    arguments_present,
    async_allowed,
    correlated,
    executed,
    final,
    accepted,
    readable
FROM live_plugin_action_execute
WHERE action_id = ? AND target_keys = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_action_execute table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_action_execute_no_update",
        """
        CREATE TRIGGER live_plugin_action_execute_no_update
        BEFORE UPDATE ON live_plugin_action_execute
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_action_execute_no_delete",
        """
        CREATE TRIGGER live_plugin_action_execute_no_delete
        BEFORE DELETE ON live_plugin_action_execute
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


def _present(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _target_keys_text(accepted: dict[str, object]) -> str:
    if "target_keys" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["target_keys"]
    if type(value) is not tuple or len(value) == 0:
        raise ObservationError("history_rewrite")
    for key in value:
        if type(key) is not str or key == "":
            raise ObservationError("history_rewrite")
    if tuple(sorted(value)) != value:
        raise ObservationError("history_rewrite")
    return "\n".join(value)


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


def _execute_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _present(accepted, "action_id"),
        _target_keys_text(accepted),
        _true_bit(accepted, "arguments_present"),
        _true_bit(accepted, "async_allowed"),
        _true_bit(accepted, "correlated"),
        _false_bit(accepted, "executed"),
        _false_bit(accepted, "final"),
        _accepted_bit(accepted),
        _readable(accepted),
    )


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


def store_plugin_action_execute(
    conn: sqlite3.Connection,
    *,
    action_id: object,
    target: object,
    arguments: object,
    request_id: object,
    may_be_async: object = True,
    assumes_final: object = False,
    executes: object = False,
    joins: object = False,
    stores: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same pair does not write again."""
    accepted = check_plugin_action_execute(
        action_id=action_id,
        target=target,
        arguments=arguments,
        request_id=request_id,
        may_be_async=may_be_async,
        assumes_final=assumes_final,
        executes=executes,
        joins=joins,
        stores=stores,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _execute_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
