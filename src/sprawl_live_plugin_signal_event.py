"""Store one live plugin signal event after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin signal event is written only after check_plugin_signal_event
accepts it.
This module does not copy those rules.
The check returns kind plugin_signal_event, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin event ack row.
The check has a plugin id, a subscription id, a signal, a scope, and a payload.
The row is plugin_id, subscription_id, signal, and scope_key.
This store does not add a node id or a user id.
The scope's named value stays off the row.
The payload stays off the row.
This store does not deliver the event.
One reading is one plugin, one subscription, one signal, and one scope key.
Uniqueness is plugin_id, subscription_id, signal, and scope_key.
The same four do not write again.
Another scope key is another row.
Another signal is another row.
Another subscription is another row.
Another plugin is another row.
None of them is ever NULL.
subscribed, permitted, delivers, and payload_kept stay on the row and are
not the key.
A different one of those for the same four is history_rewrite and leaves
the row.
The signals are room.on_join_request, room.on_message, room.on_policy_change,
room.on_join, object.on_state_change, object.on_position_change,
permission.on_revoked, plugin.on_disable, plugin.on_permission_revoked,
plugin.on_subscription_terminated, and plugin.on_sandbox_warning.
The scope is one entry.
The names are room_id, object_id, node_id, and plugin_id.
The named value stays off the row.
subscribed is true.
permitted is true.
delivers is false.
payload_kept is false.
A claim that the check delivers the event, delivers true, is does_not_deliver
and writes nothing.
keeps_payload true is does_not_keep and writes nothing.
subscribed false is not_subscribed and writes nothing.
permitted false is not_permitted and writes nothing.
An empty payload object is still unread.
The check does not deliver.
This store does not deliver.
It does not join.
The row records kind, plugin_id, subscription_id, signal, scope_key,
subscribed, permitted, delivers, and payload_kept, plus the accepted bit and
that the row is readable.
The bools are integers.
plugin_id, subscription_id, signal, and scope_key are text and are never empty.
A missing kind still records the row.
A plain kind of plugin_signal_event is the same row.
A kind that is not plugin_signal_event is history_rewrite.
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
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A string subclass of a plugin id is history_rewrite.
A missing subscription id, an empty subscription id, or a subscription id
whose type is not str is history_rewrite.
A string subclass of a subscription id is history_rewrite.
A missing signal, an empty signal, or a signal whose type is not str is
history_rewrite.
A string subclass of a signal is history_rewrite.
A returned signal that is not one of the eleven is history_rewrite.
A missing scope key, an empty scope key, or a scope key that is not a string
is history_rewrite when it is not a str subclass of an allowed key.
A returned scope key that is a str subclass of room_id, object_id, node_id,
or plugin_id still records as that plain key.
The check accepts that key.
The row stores the plain string.
A scope key that is not one of those four is history_rewrite.
subscribed missing records as true.
False, or a value that is not a bool, is history_rewrite.
permitted missing records as true.
False, or a value that is not a bool, is history_rewrite.
delivers missing records as false.
True, or a value that is not a bool, is history_rewrite.
payload_kept missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str, type is dict, and type is bool.
A string subclass is not a string.
A dict subclass is not a dict.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: delivers false, keeps_payload false,
joins false, stores false, holds_sol false, writes_balance false, and
routes_sol false.
plugin_id, subscription_id, signal, scope, payload, subscribed, and permitted
have no defaults.
The store passes them through.
keeps_payload, joins, stores, holds_sol, writes_balance, routes_sol, and
stored stay off the row.
The scope's named value and the payload stay off the row.
The check returns joins, delivers, payload_kept, subscribed, permitted,
holds_sol, writes_balance, routes_sol, and stored on an accepted reading.
It does not return keeps_payload.
delivers is false and stays on the row.
payload_kept is false and stays on the row.
subscribed and permitted are true and stay on the row.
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
It does not deliver and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_signal_event import (
    ObservationError,
    check_plugin_signal_event,
)

_TABLE = "live_plugin_signal_event"
_KIND = "plugin_signal_event"
_SIGNALS = frozenset(
    {
        "room.on_join_request",
        "room.on_message",
        "room.on_policy_change",
        "room.on_join",
        "object.on_state_change",
        "object.on_position_change",
        "permission.on_revoked",
        "plugin.on_disable",
        "plugin.on_permission_revoked",
        "plugin.on_subscription_terminated",
        "plugin.on_sandbox_warning",
    }
)
_SCOPE_KEYS = ("room_id", "object_id", "node_id", "plugin_id")
_OFF = (
    "keeps_payload",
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
CREATE TABLE IF NOT EXISTS live_plugin_signal_event (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    signal TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    subscribed INTEGER NOT NULL,
    permitted INTEGER NOT NULL,
    delivers INTEGER NOT NULL,
    payload_kept INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id, subscription_id, signal, scope_key)
)
"""

_INSERT = """
INSERT INTO live_plugin_signal_event (
    kind,
    plugin_id,
    subscription_id,
    signal,
    scope_key,
    subscribed,
    permitted,
    delivers,
    payload_kept,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    subscription_id,
    signal,
    scope_key,
    subscribed,
    permitted,
    delivers,
    payload_kept,
    accepted,
    readable
FROM live_plugin_signal_event
WHERE plugin_id = ? AND subscription_id = ? AND signal = ? AND scope_key = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_signal_event table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_signal_event_no_update",
        """
        CREATE TRIGGER live_plugin_signal_event_no_update
        BEFORE UPDATE ON live_plugin_signal_event
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_signal_event_no_delete",
        """
        CREATE TRIGGER live_plugin_signal_event_no_delete
        BEFORE DELETE ON live_plugin_signal_event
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


def _signal(accepted: dict[str, object]) -> str:
    if "signal" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["signal"]
    if type(value) is not str or value not in _SIGNALS:
        raise ObservationError("history_rewrite")
    return value


def _scope_key(accepted: dict[str, object]) -> str:
    if "scope_key" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["scope_key"]
    if type(value) is str:
        if value in _SCOPE_KEYS:
            return value
        raise ObservationError("history_rewrite")
    if isinstance(value, str):
        for plain in _SCOPE_KEYS:
            if value == plain:
                return plain
    raise ObservationError("history_rewrite")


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


def _event_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _present(accepted, "plugin_id"),
        _present(accepted, "subscription_id"),
        _signal(accepted),
        _scope_key(accepted),
        _true_bit(accepted, "subscribed"),
        _true_bit(accepted, "permitted"),
        _false_bit(accepted, "delivers"),
        _false_bit(accepted, "payload_kept"),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[2], key[3], key[4])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_signal_event(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    subscription_id: object,
    signal: object,
    scope: object,
    payload: object,
    subscribed: object,
    permitted: object,
    delivers: object = False,
    keeps_payload: object = False,
    joins: object = False,
    stores: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same four do not write again."""
    accepted = check_plugin_signal_event(
        plugin_id=plugin_id,
        subscription_id=subscription_id,
        signal=signal,
        scope=scope,
        payload=payload,
        subscribed=subscribed,
        permitted=permitted,
        delivers=delivers,
        keeps_payload=keeps_payload,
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
    key = _event_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
