"""Store one live plugin host disable after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin host disable is written only after check_plugin_on_disable accepts it.
This module does not copy those rules.
The check returns kind plugin_host_event, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin signal event row.
The check has a reason and a deadline_ms.
Those are the row.
This store does not add a plugin id, a node id, or a user id.
event_kind is plugin.on_disable on every row.
This store does not emit the event.
It does not call check_plugin_on_permission_revoked.
It does not call check_plugin_on_subscription_terminated.
Those two stay in sprawl_plugin_host_events.py.
They are not this row.
One reading is one reason and one deadline.
Uniqueness is reason and deadline_ms.
The same pair does not write again.
Another deadline is another row.
Another reason is another row.
reason is never NULL.
deadline_ms is never NULL.
A deadline of 0 is a row.
stops_new_work, local_state_closed, may_terminate_after_window, and emitted
stay on the row and are not the key.
A different one of those for the same pair is history_rewrite and leaves the
row.
stops_new_work is true on every row.
local_state_closed is true.
may_terminate_after_window is true.
emitted is false.
A flush with closes false is the same reading as a close with flushes false.
The second does not write again.
flushes and closes stay off the row.
The check does not emit.
This store does not emit.
It does not join.
The row records kind, event_kind, reason, deadline_ms, stops_new_work,
local_state_closed, may_terminate_after_window, and emitted, plus the
accepted bit and that the row is readable.
The bools are integers.
event_kind and reason are text and are never empty.
deadline_ms is an integer and may be 0.
A missing kind still records the row.
A plain kind of plugin_host_event is the same row.
A kind that is not plugin_host_event is history_rewrite.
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
A missing event_kind still records as plugin.on_disable.
An event_kind that is not that plain string is history_rewrite.
A string subclass of that event kind is history_rewrite.
A missing reason, an empty reason, a reason of only spaces, or a reason
whose type is not str is history_rewrite.
A string subclass of a reason is history_rewrite.
A missing deadline_ms is history_rewrite.
A deadline whose type is not int is history_rewrite.
A bool is history_rewrite.
A deadline below 0 is history_rewrite.
A deadline of 0 records as 0.
stops_new_work missing records as true.
False, or a value that is not a bool, is history_rewrite.
local_state_closed missing records as true.
False, or a value that is not a bool, is history_rewrite.
may_terminate_after_window missing records as true.
False, or a value that is not a bool, is history_rewrite.
emitted missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str, type is int, and type is bool.
A string subclass is not a string.
A bool is not an int.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: stops_new_work true, flushes true,
closes false, terminates_before_window false, requires_termination false,
emits false, joins false, stores false, holds_sol false,
writes_balance false, and routes_sol false.
reason and deadline_ms have no defaults.
The store passes them through.
flushes, closes, terminates_before_window, requires_termination, emits,
joins, stores, holds_sol, writes_balance, routes_sol, and stored stay off
the row.
The check returns joins, emitted, stops_new_work, local_state_closed,
may_terminate_after_window, holds_sol, writes_balance, routes_sol, and
stored on an accepted reading.
It does not return flushes, closes, terminates_before_window,
requires_termination, or emits.
emitted is false and stays on the row.
stops_new_work, local_state_closed, and may_terminate_after_window are true
and stay on the row.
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
It does not emit and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_host_events import ObservationError, check_plugin_on_disable

_TABLE = "live_plugin_host_disable"
_KIND = "plugin_host_event"
_EVENT = "plugin.on_disable"
_OFF = (
    "flushes",
    "closes",
    "terminates_before_window",
    "requires_termination",
    "emits",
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
CREATE TABLE IF NOT EXISTS live_plugin_host_disable (
    kind TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    reason TEXT NOT NULL,
    deadline_ms INTEGER NOT NULL,
    stops_new_work INTEGER NOT NULL,
    local_state_closed INTEGER NOT NULL,
    may_terminate_after_window INTEGER NOT NULL,
    emitted INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (reason, deadline_ms)
)
"""

_INSERT = """
INSERT INTO live_plugin_host_disable (
    kind,
    event_kind,
    reason,
    deadline_ms,
    stops_new_work,
    local_state_closed,
    may_terminate_after_window,
    emitted,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    event_kind,
    reason,
    deadline_ms,
    stops_new_work,
    local_state_closed,
    may_terminate_after_window,
    emitted,
    accepted,
    readable
FROM live_plugin_host_disable
WHERE reason = ? AND deadline_ms = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_host_disable table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_host_disable_no_update",
        """
        CREATE TRIGGER live_plugin_host_disable_no_update
        BEFORE UPDATE ON live_plugin_host_disable
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_host_disable_no_delete",
        """
        CREATE TRIGGER live_plugin_host_disable_no_delete
        BEFORE DELETE ON live_plugin_host_disable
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


def _event_kind(accepted: dict[str, object]) -> str:
    if "event_kind" not in accepted:
        return _EVENT
    value = accepted["event_kind"]
    if type(value) is not str or value != _EVENT:
        raise ObservationError("history_rewrite")
    return _EVENT


def _reason(accepted: dict[str, object]) -> str:
    if "reason" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["reason"]
    if type(value) is not str or value.strip() == "":
        raise ObservationError("history_rewrite")
    return value


def _deadline(accepted: dict[str, object]) -> int:
    if "deadline_ms" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["deadline_ms"]
    if type(value) is not int or value < 0:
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


def _disable_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _event_kind(accepted),
        _reason(accepted),
        _deadline(accepted),
        _true_bit(accepted, "stops_new_work"),
        _true_bit(accepted, "local_state_closed"),
        _true_bit(accepted, "may_terminate_after_window"),
        _false_bit(accepted, "emitted"),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[2], key[3])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_on_disable(
    conn: sqlite3.Connection,
    *,
    reason: object,
    deadline_ms: object,
    stops_new_work: object = True,
    flushes: object = True,
    closes: object = False,
    terminates_before_window: object = False,
    requires_termination: object = False,
    emits: object = False,
    joins: object = False,
    stores: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same pair does not write again."""
    accepted = check_plugin_on_disable(
        reason=reason,
        deadline_ms=deadline_ms,
        stops_new_work=stops_new_work,
        flushes=flushes,
        closes=closes,
        terminates_before_window=terminates_before_window,
        requires_termination=requires_termination,
        emits=emits,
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
    key = _disable_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
