"""Store one live plugin signal delivery after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin signal delivery is written only after check_plugin_signal_delivery
accepts it.
This module does not copy those rules.
The check returns kind plugin_signal_delivery, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin client operation row.
The check has a session and a signal.
The subject the check returns is part of that same row.
This store does not add a node id or a user id.
This store does not subscribe.
It does not call check_plugin_client_op.
That reading is already stored.
It is not this delivery.
One reading is one session, one signal, and the room the check returns.
Uniqueness is session, signal, and room_id.
The same reading does not write again.
Another session, signal, or room is another row.
A primary key on those three is fine.
The room is not stripped here.
The store passes the check's room through.
scope, permission, and fidelity stay on the row and are not the key.
A different one of those for the same reading is history_rewrite and leaves
the row.
A join scope is the text room_id.
A wake scope is empty text.
A join permission is room.join_request_inspect.
A wake permission is empty text.
A join fidelity is recover.
A wake fidelity is latest.
A missing one of those still records the text for that signal.
subscribed, joins, delivers, and freezes_catalog stay off the row.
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
It does not subscribe, does not deliver, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_signal_delivery import (
    ObservationError,
    check_plugin_signal_delivery,
)

_TABLE = "live_plugin_signal_delivery"
_KIND = "plugin_signal_delivery"
_SESSIONS = frozenset({"one_shot", "resident"})
_JOIN = "room.on_join_request"
_WAKE = "resident.wake"
_SIGNALS = frozenset({_JOIN, _WAKE})
_PERMISSION = "room.join_request_inspect"
_OFF = (
    "subscribed",
    "joins",
    "delivers",
    "freezes_catalog",
    "subscribes",
    "stores",
    "freezes",
    "replays",
    "names_room",
    "permitted",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_signal_delivery (
    kind TEXT NOT NULL,
    session TEXT NOT NULL,
    signal TEXT NOT NULL,
    scope TEXT NOT NULL,
    room_id TEXT NOT NULL,
    permission TEXT NOT NULL,
    fidelity TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (session, signal, room_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_signal_delivery (
    kind,
    session,
    signal,
    scope,
    room_id,
    permission,
    fidelity,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    session,
    signal,
    scope,
    room_id,
    permission,
    fidelity,
    accepted,
    readable
FROM live_plugin_signal_delivery
WHERE session = ?
  AND signal = ?
  AND room_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_signal_delivery table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_signal_delivery_no_update",
        """
        CREATE TRIGGER live_plugin_signal_delivery_no_update
        BEFORE UPDATE ON live_plugin_signal_delivery
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_signal_delivery_no_delete",
        """
        CREATE TRIGGER live_plugin_signal_delivery_no_delete
        BEFORE DELETE ON live_plugin_signal_delivery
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


def _signal(accepted: dict[str, object]) -> str:
    if "signal" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["signal"]
    if type(value) is not str or value not in _SIGNALS:
        raise ObservationError("history_rewrite")
    return value


def _label(accepted: dict[str, object], field: str, want: str) -> str:
    if field not in accepted:
        return want
    value = accepted[field]
    if type(value) is not str or value != want:
        raise ObservationError("history_rewrite")
    return want


def _room(accepted: dict[str, object], session: str, signal: str) -> str:
    if signal == _WAKE:
        if session != "resident":
            raise ObservationError("history_rewrite")
        return _label(accepted, "room_id", "")
    if "room_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["room_id"]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    if session == "resident" and value != value.strip():
        raise ObservationError("history_rewrite")
    return value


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
    signal = _signal(accepted)
    room_id = _room(accepted, session, signal)
    wake = signal == _WAKE
    return (
        _row_kind(accepted),
        session,
        signal,
        _label(accepted, "scope", "" if wake else "room_id"),
        room_id,
        _label(accepted, "permission", "" if wake else _PERMISSION),
        _label(accepted, "fidelity", "latest" if wake else "recover"),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[2], key[4])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_signal_delivery(
    conn: sqlite3.Connection,
    *,
    session: object,
    signal: object,
    scope: object,
    room_id: object = "",
    permitted: object = True,
    subscribes: object = False,
    joins: object = False,
    stores: object = False,
    freezes: object = False,
    replays: object = False,
    names_room: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted delivery. The same reading does not write again."""
    accepted = check_plugin_signal_delivery(
        session=session,
        signal=signal,
        scope=scope,
        room_id=room_id,
        permitted=permitted,
        subscribes=subscribes,
        joins=joins,
        stores=stores,
        freezes=freezes,
        replays=replays,
        names_room=names_room,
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
