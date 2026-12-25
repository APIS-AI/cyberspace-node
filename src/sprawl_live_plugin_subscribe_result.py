"""Store one live plugin subscribe result after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin subscribe result is written only after check_plugin_subscribe_result
accepts it.
This module does not copy those rules.
The check returns kind plugin_subscribe_result, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin permissions row.
The check has no plugin id, no node id, and no user id.
This store does not add any of them.
The subscription id, the scope's named value, and the filters stay off the row.
This store does not add those columns.
One reading is one signal and one scope.
The scope on the row is the key only: room_id, object_id, node_id, or plugin_id.
Uniqueness is signal and scope.
The same pair does not write again.
Another scope is another row.
Another signal is another row.
signal and scope are never NULL.
filters_present, buffered, at_least_once, fidelity, and correlated_by stay on
the row and are not the key.
A different one of those for the same pair is history_rewrite and leaves the row.
The signals are room.on_join_request, room.on_message, room.on_policy_change,
room.on_join, object.on_state_change, object.on_position_change,
permission.on_revoked, plugin.on_disable, plugin.on_permission_revoked,
plugin.on_subscription_terminated, and plugin.on_sandbox_warning.
object.on_position_change is latest.
Every other signal is recover.
buffered is true on every row.
at_least_once is false only for object.on_position_change.
fidelity is latest only for that signal and recover otherwise.
correlated_by is event_id on every row.
filters_present is true only when the caller passed a dict.
An omitted filters is false.
An empty dict is present.
The check does not subscribe, does not issue the id, and does not rewrite the
signal.
This store does not subscribe.
It does not join.
The position-change delivery stays in sprawl_plugin_signal_subscribe.py.
This store does not call that module.
The row records kind, signal, scope, filters_present, buffered, at_least_once,
fidelity, and correlated_by, plus the accepted bit and that the row is readable.
The bools are integers.
fidelity and correlated_by are text and are never empty.
A missing kind still records the row.
A plain kind of plugin_subscribe_result is the same row.
A kind that is not plugin_subscribe_result is history_rewrite.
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
A missing signal, an empty signal, or a signal whose type is not str is
history_rewrite.
A returned signal that is not in the set is history_rewrite.
A string subclass of a signal is history_rewrite.
A missing scope, an empty scope, or a scope whose type is not str is
history_rewrite.
A returned scope that is not room_id, object_id, node_id, or plugin_id is
history_rewrite.
A string subclass of a scope is history_rewrite.
filters_present missing records as true when the store passed a dict and false
when filters was omitted.
A present filters_present that is not a bool, or that is not that bit, is
history_rewrite.
buffered missing records as true.
False, or a value that is not a bool, is history_rewrite.
at_least_once missing records as false when the signal is
object.on_position_change and true otherwise.
A present bit that does not match the signal, or that is not a bool, is
history_rewrite.
fidelity missing records as latest when the signal is object.on_position_change
and recover otherwise.
A present fidelity whose type is not str, or that is not that word, is
history_rewrite.
A string subclass of a fidelity is history_rewrite.
correlated_by missing records as event_id.
A present correlated_by that is not that plain string is history_rewrite.
A string subclass of it is history_rewrite.
The check uses type is str, type is dict, and type is bool.
A string subclass is not a string.
A dict subclass is not a dict.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: filters omitted, buffered true,
at_least_once None, correlates_by_event_id true, applies_filters false,
read_by_client false, subscribes false, issues false, rewrites false,
joins false, holds_sol false, writes_balance false, and routes_sol false.
signal, scope, and subscription_id have no defaults.
The store passes them through.
The store passes filters only when the caller passed filters.
Passing None as filters is malformed_filters, not the omit.
joins, subscribed, issued, filters_applied, filters_read, rewritten, holds_sol,
writes_balance, routes_sol, stored, subscription_id, filters, subscribes,
issues, rewrites, applies_filters, read_by_client, and correlates_by_event_id
stay off the row.
The check returns joins, subscribed, issued, filters_applied, filters_read,
rewritten, holds_sol, writes_balance, routes_sol, and stored false on an
accepted reading.
It does not return subscription_id, filters, subscribes, issues, rewrites,
applies_filters, read_by_client, or correlates_by_event_id.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not subscribe and it does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_subscribe_result import (
    ObservationError,
    check_plugin_subscribe_result,
)

_TABLE = "live_plugin_subscribe_result"
_KIND = "plugin_subscribe_result"
_LATEST = "object.on_position_change"
_EVENT = "event_id"
_SIGNALS = frozenset({
    "room.on_join_request",
    "room.on_message",
    "room.on_policy_change",
    "room.on_join",
    "object.on_state_change",
    _LATEST,
    "permission.on_revoked",
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
})
_SCOPES = frozenset({"room_id", "object_id", "node_id", "plugin_id"})
_OFF = (
    "joins",
    "subscribed",
    "issued",
    "filters_applied",
    "filters_read",
    "rewritten",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "subscription_id",
    "filters",
    "subscribes",
    "issues",
    "rewrites",
    "applies_filters",
    "read_by_client",
    "correlates_by_event_id",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)


class _Omit:
    pass


OMITTED = _Omit()

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_subscribe_result (
    kind TEXT NOT NULL,
    signal TEXT NOT NULL,
    scope TEXT NOT NULL,
    filters_present INTEGER NOT NULL,
    buffered INTEGER NOT NULL,
    at_least_once INTEGER NOT NULL,
    fidelity TEXT NOT NULL,
    correlated_by TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (signal, scope)
)
"""

_INSERT = """
INSERT INTO live_plugin_subscribe_result (
    kind,
    signal,
    scope,
    filters_present,
    buffered,
    at_least_once,
    fidelity,
    correlated_by,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    signal,
    scope,
    filters_present,
    buffered,
    at_least_once,
    fidelity,
    correlated_by,
    accepted,
    readable
FROM live_plugin_subscribe_result
WHERE signal = ? AND scope = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_subscribe_result table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_subscribe_result_no_update",
        """
        CREATE TRIGGER live_plugin_subscribe_result_no_update
        BEFORE UPDATE ON live_plugin_subscribe_result
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_subscribe_result_no_delete",
        """
        CREATE TRIGGER live_plugin_subscribe_result_no_delete
        BEFORE DELETE ON live_plugin_subscribe_result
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


def _signal(accepted: dict[str, object]) -> str:
    if "signal" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["signal"]
    if type(value) is not str or value not in _SIGNALS:
        raise ObservationError("history_rewrite")
    return value


def _scope(accepted: dict[str, object]) -> str:
    if "scope" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["scope"]
    if type(value) is not str or value not in _SCOPES:
        raise ObservationError("history_rewrite")
    return value


def _filters_bit(accepted: dict[str, object], filters: object) -> int:
    expected = type(filters) is dict
    if "filters_present" not in accepted:
        return 1 if expected else 0
    value = accepted["filters_present"]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _buffered(accepted: dict[str, object]) -> int:
    if "buffered" not in accepted:
        return 1
    value = accepted["buffered"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _once(accepted: dict[str, object], signal: str) -> int:
    expected = signal != _LATEST
    if "at_least_once" not in accepted:
        return 1 if expected else 0
    value = accepted["at_least_once"]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _fidelity(accepted: dict[str, object], signal: str) -> str:
    expected = "latest" if signal == _LATEST else "recover"
    if "fidelity" not in accepted:
        return expected
    value = accepted["fidelity"]
    if type(value) is not str or value != expected:
        raise ObservationError("history_rewrite")
    return expected


def _correlated(accepted: dict[str, object]) -> str:
    if "correlated_by" not in accepted:
        return _EVENT
    value = accepted["correlated_by"]
    if type(value) is not str or value != _EVENT:
        raise ObservationError("history_rewrite")
    return _EVENT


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


def _result_key(
    accepted: dict[str, object],
    filters: object,
) -> tuple[object, ...]:
    signal = _signal(accepted)
    return (
        _row_kind(accepted),
        signal,
        _scope(accepted),
        _filters_bit(accepted, filters),
        _buffered(accepted),
        _once(accepted, signal),
        _fidelity(accepted, signal),
        _correlated(accepted),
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


def store_plugin_subscribe_result(
    conn: sqlite3.Connection,
    *,
    signal: object,
    scope: object,
    subscription_id: object,
    filters: object = OMITTED,
    buffered: object = True,
    at_least_once: object = None,
    correlates_by_event_id: object = True,
    applies_filters: object = False,
    read_by_client: object = False,
    subscribes: object = False,
    issues: object = False,
    rewrites: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same pair does not write again."""
    call: dict[str, object] = {
        "signal": signal,
        "scope": scope,
        "subscription_id": subscription_id,
        "buffered": buffered,
        "at_least_once": at_least_once,
        "correlates_by_event_id": correlates_by_event_id,
        "applies_filters": applies_filters,
        "read_by_client": read_by_client,
        "subscribes": subscribes,
        "issues": issues,
        "rewrites": rewrites,
        "joins": joins,
        "holds_sol": holds_sol,
        "writes_balance": writes_balance,
        "routes_sol": routes_sol,
    }
    if filters is not OMITTED:
        call["filters"] = filters
    accepted = check_plugin_subscribe_result(**call)
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _result_key(accepted, filters)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
