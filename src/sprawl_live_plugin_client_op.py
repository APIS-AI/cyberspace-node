"""Store one live plugin client operation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin client operation is written only after check_plugin_client_op
accepts it.
This module does not copy those rules.
The check returns kind plugin_client_op, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin delegation row.
The check has a session and an op.
The subject the check returns is part of that same row.
This store does not add a node id or a user id.
This store does not answer the operation.
It does not call check_plugin_delegation.
That reading is already stored.
It is not this operation.
One reading is one session, one op, and that subject.
Uniqueness is session, op, signal, subscription_id, event_id, status,
execution_mode, and sandbox_status.
The same reading does not write again.
Another session, op, or subject is another row.
A primary key on those eight is fine.
A signal, a subscription id, an event id, a status, a mode, and a sandbox
are not stripped here.
The store passes them through.
in_table, answered, delegated, delivered, host_actions, action_schemas,
activation_scope, lifecycle, and capabilities stay on the row and are not
the key.
A different one of those for the same reading is history_rewrite and leaves
the row.
host.ready is not one of the seven rows.
in_table is false for that op and true for the others.
A missing in_table still records that bit.
answered is true on every row.
A missing answered still records as true.
delegated is true only for plugin.call.
delivered is true only for event.ack.
host_actions, action_schemas, and activation_scope are true only for
host.get_context.
A missing one of those still records the bit for that op.
lifecycle and capabilities are the context catalogs.
A missing one on host.get_context still records that catalog.
They are empty text on every other op.
grants, joins, subscribes, executes, and acks stay off the row.
They are false on an accepted reading.
holds_sol, writes_balance, routes_sol, and stored stay off the row.
A missing one of those still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not answer the operation and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_client_ops import (
    ObservationError,
    check_plugin_client_op,
)

_TABLE = "live_plugin_client_op"
_KIND = "plugin_client_op"
_SESSIONS = frozenset({"one_shot", "resident"})
_OPS = frozenset(
    {
        "host.get_context",
        "host.get_permissions",
        "signal.subscribe",
        "signal.unsubscribe",
        "action.execute",
        "plugin.call",
        "event.ack",
        "host.ready",
    }
)
_SIGNALS = frozenset({"room.on_join_request", "resident.wake"})
_SANDBOX = frozenset({"available", "unavailable"})
_LIFECYCLE = ("status", "execution_mode", "sandbox_status")
_LIFECYCLE_TEXT = "status,execution_mode,sandbox_status"
_CAPABILITIES = (
    "host.get_context",
    "host.get_permissions",
    "signal.subscribe",
    "action.execute",
    "plugin.call",
    "event.ack",
)
_CAPABILITIES_TEXT = (
    "host.get_context,host.get_permissions,signal.subscribe,"
    "action.execute,plugin.call,event.ack"
)
_OFF = (
    "grants",
    "joins",
    "subscribes",
    "executes",
    "acks",
    "answers",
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
CREATE TABLE IF NOT EXISTS live_plugin_client_op (
    kind TEXT NOT NULL,
    session TEXT NOT NULL,
    op TEXT NOT NULL,
    signal TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    status TEXT NOT NULL,
    execution_mode TEXT NOT NULL,
    sandbox_status TEXT NOT NULL,
    in_table INTEGER NOT NULL,
    answered INTEGER NOT NULL,
    delegated INTEGER NOT NULL,
    delivered INTEGER NOT NULL,
    host_actions INTEGER NOT NULL,
    action_schemas INTEGER NOT NULL,
    activation_scope INTEGER NOT NULL,
    lifecycle TEXT NOT NULL,
    capabilities TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        session,
        op,
        signal,
        subscription_id,
        event_id,
        status,
        execution_mode,
        sandbox_status
    )
)
"""

_INSERT = """
INSERT INTO live_plugin_client_op (
    kind,
    session,
    op,
    signal,
    subscription_id,
    event_id,
    status,
    execution_mode,
    sandbox_status,
    in_table,
    answered,
    delegated,
    delivered,
    host_actions,
    action_schemas,
    activation_scope,
    lifecycle,
    capabilities,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    session,
    op,
    signal,
    subscription_id,
    event_id,
    status,
    execution_mode,
    sandbox_status,
    in_table,
    answered,
    delegated,
    delivered,
    host_actions,
    action_schemas,
    activation_scope,
    lifecycle,
    capabilities,
    accepted,
    readable
FROM live_plugin_client_op
WHERE session = ?
  AND op = ?
  AND signal = ?
  AND subscription_id = ?
  AND event_id = ?
  AND status = ?
  AND execution_mode = ?
  AND sandbox_status = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_client_op table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_client_op_no_update",
        """
        CREATE TRIGGER live_plugin_client_op_no_update
        BEFORE UPDATE ON live_plugin_client_op
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_client_op_no_delete",
        """
        CREATE TRIGGER live_plugin_client_op_no_delete
        BEFORE DELETE ON live_plugin_client_op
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


def _session(accepted: dict[str, object]) -> str:
    if "session" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["session"]
    if type(value) is not str or value not in _SESSIONS:
        raise ObservationError("history_rewrite")
    return value


def _op(accepted: dict[str, object]) -> str:
    if "op" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["op"]
    if type(value) is not str or value not in _OPS:
        raise ObservationError("history_rewrite")
    return value


def _text(accepted: dict[str, object], field: str) -> str | None:
    if field not in accepted:
        return None
    value = accepted[field]
    if type(value) is not str:
        raise ObservationError("history_rewrite")
    return value


def _blank(accepted: dict[str, object], field: str) -> None:
    value = _text(accepted, field)
    if value not in (None, ""):
        raise ObservationError("history_rewrite")


def _subjects(
    accepted: dict[str, object],
    session: str,
    op: str,
) -> tuple[str, str, str, str, str, str]:
    signal = _text(accepted, "signal")
    subscription_id = _text(accepted, "subscription_id")
    event_id = _text(accepted, "event_id")
    status = _text(accepted, "status")
    execution_mode = _text(accepted, "execution_mode")
    sandbox_status = _text(accepted, "sandbox_status")
    if op == "signal.subscribe":
        if signal not in _SIGNALS:
            raise ObservationError("history_rewrite")
        if signal == "resident.wake" and session != "resident":
            raise ObservationError("history_rewrite")
        _blank(accepted, "subscription_id")
        _blank(accepted, "event_id")
        _blank(accepted, "status")
        _blank(accepted, "execution_mode")
        _blank(accepted, "sandbox_status")
        return signal, "", "", "", "", ""
    if op == "signal.unsubscribe":
        if session != "resident" or subscription_id in (None, ""):
            raise ObservationError("history_rewrite")
        _blank(accepted, "signal")
        _blank(accepted, "event_id")
        _blank(accepted, "status")
        _blank(accepted, "execution_mode")
        _blank(accepted, "sandbox_status")
        return "", subscription_id, "", "", "", ""
    if op == "event.ack":
        if event_id in (None, ""):
            raise ObservationError("history_rewrite")
        _blank(accepted, "signal")
        _blank(accepted, "subscription_id")
        _blank(accepted, "status")
        _blank(accepted, "execution_mode")
        _blank(accepted, "sandbox_status")
        return "", "", event_id, "", "", ""
    if op == "host.get_context":
        if status in (None, "") or execution_mode is None:
            raise ObservationError("history_rewrite")
        if sandbox_status not in _SANDBOX:
            raise ObservationError("history_rewrite")
        _blank(accepted, "signal")
        _blank(accepted, "subscription_id")
        _blank(accepted, "event_id")
        return "", "", "", status, execution_mode, sandbox_status
    if op == "host.ready":
        if session != "resident":
            raise ObservationError("history_rewrite")
        if status is None:
            status = "ready"
        elif status != "ready":
            raise ObservationError("history_rewrite")
        _blank(accepted, "signal")
        _blank(accepted, "subscription_id")
        _blank(accepted, "event_id")
        _blank(accepted, "execution_mode")
        _blank(accepted, "sandbox_status")
        return "", "", "", status, "", ""
    if op == "plugin.call" and session != "one_shot":
        raise ObservationError("history_rewrite")
    _blank(accepted, "signal")
    _blank(accepted, "subscription_id")
    _blank(accepted, "event_id")
    _blank(accepted, "status")
    _blank(accepted, "execution_mode")
    _blank(accepted, "sandbox_status")
    return "", "", "", "", "", ""


def _bit(accepted: dict[str, object], field: str, on: bool) -> int:
    if field not in accepted:
        return 1 if on else 0
    value = accepted[field]
    if type(value) is not bool or value is not on:
        raise ObservationError("history_rewrite")
    return 1 if on else 0


def _names(
    accepted: dict[str, object],
    field: str,
    text: str,
    names: tuple[str, ...],
    required: bool,
) -> str:
    if field not in accepted:
        return text if required else ""
    value = accepted[field]
    if not required:
        if value == "":
            return ""
        raise ObservationError("history_rewrite")
    if type(value) is not tuple or len(value) != len(names):
        raise ObservationError("history_rewrite")
    for item, want in zip(value, names):
        if type(item) is not str or item != want:
            raise ObservationError("history_rewrite")
    return text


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
    session = _session(accepted)
    op = _op(accepted)
    signal, subscription_id, event_id, status, execution_mode, sandbox_status = (
        _subjects(accepted, session, op)
    )
    context = op == "host.get_context"
    return (
        _row_kind(accepted),
        session,
        op,
        signal,
        subscription_id,
        event_id,
        status,
        execution_mode,
        sandbox_status,
        _bit(accepted, "in_table", op != "host.ready"),
        _bit(accepted, "answered", True),
        _bit(accepted, "delegated", op == "plugin.call"),
        _bit(accepted, "delivered", op == "event.ack"),
        _bit(accepted, "host_actions", context),
        _bit(accepted, "action_schemas", context),
        _bit(accepted, "activation_scope", context),
        _names(
            accepted,
            "lifecycle",
            _LIFECYCLE_TEXT,
            _LIFECYCLE,
            context,
        ),
        _names(
            accepted,
            "capabilities",
            _CAPABILITIES_TEXT,
            _CAPABILITIES,
            context,
        ),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:9]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_client_op(
    conn: sqlite3.Connection,
    *,
    session: object,
    op: object,
    signal: object = "",
    subscription_id: object = "",
    event_id: object = "",
    delivered_event_id: object = "",
    delegated: object = None,
    status: object = None,
    lifecycle: object = None,
    capabilities: object = None,
    adds_host_actions: object = False,
    adds_action_schemas: object = False,
    adds_activation_scope: object = False,
    grants: object = False,
    answers: object = False,
    subscribes: object = False,
    executes: object = False,
    acks: object = False,
    joins: object = False,
    stores: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted operation. The same reading does not write again."""
    accepted = check_plugin_client_op(
        session=session,
        op=op,
        signal=signal,
        subscription_id=subscription_id,
        event_id=event_id,
        delivered_event_id=delivered_event_id,
        delegated=delegated,
        status=status,
        lifecycle=lifecycle,
        capabilities=capabilities,
        adds_host_actions=adds_host_actions,
        adds_action_schemas=adds_action_schemas,
        adds_activation_scope=adds_activation_scope,
        grants=grants,
        answers=answers,
        subscribes=subscribes,
        executes=executes,
        acks=acks,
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
    key = _table_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
