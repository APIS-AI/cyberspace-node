"""Store one live plugin-signal-subscribe claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_signal_subscribe accepts it.
This module does not copy those rules.
The row records the kind, the signal it delivers, the fidelity, that delivery
is buffered, whether it is at least once, whether it is folded, that a
direct handle stays off, and that the row is readable.
The check returns the signal, the fidelity, the buffered bit, the
at-least-once bit, the folded bit, and the direct-handle bit, so those stay
on the row.
The scope, the signal input, a raw stream, an unrestricted read, a broad
read, and an unauthorized read stay off the row.
Uniqueness is the signal.
The same signal does not write again.
A false flag does not change the row.
A room scope and an object scope of the same signal are the same row.
A node scope and a plugin scope of the same signal are the same row.
A different signal is another row.
A position-change signal is the latest row.
Every other catalog signal is a recover row.
A direct handle is not a row.
A raw stream is not a row.
An unrestricted read is not a row.
A broad read is not a row.
An unauthorized read is not a row.
A different fidelity for that signal is history_rewrite and leaves the row.
A different buffered bit for that signal is history_rewrite and leaves the
row.
A different at-least-once bit for that signal is history_rewrite and leaves
the row.
A different folded bit for that signal is history_rewrite and leaves the
row.
A different direct-handle bit for that signal is history_rewrite and leaves
the row.
A different readable bit for that signal is history_rewrite and leaves the
row.
A kind that is not a plugin signal subscribe returns without a write.
A signal that is missing, not a string, empty, or not a catalog signal is
history_rewrite.
A fidelity that is missing, not a string, or not the fidelity for that
signal is history_rewrite.
A buffered bit that is missing, not a bool, or not true is history_rewrite.
An at-least-once bit that is missing, not a bool, or not the recover bit
is history_rewrite.
A folded bit that is missing, not a bool, or not the latest bit is
history_rewrite.
A direct-handle bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a scope, a signal input, a raw stream, an unrestricted
read, a broad read, or an unauthorized read is history_rewrite.
A bad signal, a bad scope, a direct handle, a raw stream, an unrestricted
read, a broad read, an unauthorized read, a dishonest flag, and a hold of
SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not subscribe and it does not deliver a payload.
It does not issue a subscription id.
It does not store a private key.
It does not read, write, or generate a private key.
A recover signal is at least once.
A latest signal keeps the current card.
Delivery is buffered.
A signal is scoped.
A direct handle stays off.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_signal_subscribe import (
    ObservationError,
    check_plugin_signal_subscribe,
)

_TABLE = "live_plugin_signal_subscribe"
_KIND = "plugin_signal_subscribe"
_RECOVER = "recover"
_LATEST = "latest"
_POSITION = "object.on_position_change"
_SIGNALS = frozenset((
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
))
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "scope",
    "signal",
    "raw_stream",
    "unrestricted",
    "broad",
    "unauthorized",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_signal_subscribe (
    kind TEXT NOT NULL,
    delivers TEXT NOT NULL,
    fidelity TEXT NOT NULL,
    buffered INTEGER NOT NULL,
    at_least_once INTEGER NOT NULL,
    folded INTEGER NOT NULL,
    direct_handle INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, delivers)
)
"""

_INSERT = """
INSERT INTO live_plugin_signal_subscribe (
    kind, delivers, fidelity, buffered, at_least_once, folded,
    direct_handle, readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, delivers, fidelity, buffered, at_least_once, folded,
       direct_handle, readable
FROM live_plugin_signal_subscribe
WHERE kind = ? AND delivers = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_signal_subscribe table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_signal_subscribe_no_update",
        """
        CREATE TRIGGER live_plugin_signal_subscribe_no_update
        BEFORE UPDATE ON live_plugin_signal_subscribe
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_signal_subscribe_no_delete",
        """
        CREATE TRIGGER live_plugin_signal_subscribe_no_delete
        BEFORE DELETE ON live_plugin_signal_subscribe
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


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _subscribe_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    delivers = accepted.get("delivers")
    if type(delivers) is not str or delivers not in _SIGNALS:
        raise ObservationError("history_rewrite")
    expected = _LATEST if delivers == _POSITION else _RECOVER
    fidelity = accepted.get("fidelity")
    if type(fidelity) is not str or fidelity != expected:
        raise ObservationError("history_rewrite")
    buffered = _bool_bit(accepted, "buffered")
    if buffered is not True:
        raise ObservationError("history_rewrite")
    at_least_once = _bool_bit(accepted, "at_least_once")
    folded = _bool_bit(accepted, "folded")
    if fidelity == _RECOVER:
        if at_least_once is not True or folded is not False:
            raise ObservationError("history_rewrite")
    elif at_least_once is not False or folded is not True:
        raise ObservationError("history_rewrite")
    direct_handle = _bool_bit(accepted, "direct_handle")
    if direct_handle is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        delivers,
        fidelity,
        1,
        1 if at_least_once else 0,
        1 if folded else 0,
        0,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_signal_subscribe(
    conn: sqlite3.Connection,
    *,
    signal: object,
    scope: object,
    direct_handle: object = False,
    raw_stream: object = False,
    unrestricted: object = False,
    broad: object = False,
    unauthorized: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same signal does not write again."""
    accepted = check_plugin_signal_subscribe(
        signal=signal,
        scope=scope,
        direct_handle=direct_handle,
        raw_stream=raw_stream,
        unrestricted=unrestricted,
        broad=broad,
        unauthorized=unauthorized,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _subscribe_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
