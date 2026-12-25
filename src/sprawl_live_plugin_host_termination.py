"""Store one live plugin subscription termination after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin subscription termination is written only after
check_plugin_on_subscription_terminated accepts it.
This module does not copy those rules.
The check returns kind plugin_host_event, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin host revocation row.
The check has a subscription id and a reason.
Those are the row.
reason_listed follows the check and stays on the row.
This store does not add a plugin id, a node id, or a user id.
event_kind is plugin.on_subscription_terminated on every row.
This store does not emit the event.
It does not call check_plugin_on_disable.
It does not call check_plugin_on_permission_revoked.
Disable and revocation are already stored.
They are not this row.
One reading is one subscription and one reason.
Uniqueness is subscription_id and reason.
The same pair does not write again.
Another reason is another row.
Another subscription is another row.
subscription_id is never NULL and never empty.
reason is never NULL and never empty.
A reason of only spaces is not a row.
reason_listed, reasons_open, signal_required, valid, and emitted stay on
the row and are not the key.
A different one of those for the same pair is history_rewrite and leaves
the row.
reasons_open is true on every row.
signal_required is false.
valid is false.
emitted is false.
reason_listed is true when the reason is permission_removed,
signal_unavailable, target_inaccessible, or policy_change.
Another reason still records, and reason_listed is false.
The list is not closed.
A subscription with surrounding spaces records as that text.
A reason with surrounding spaces records as that text.
The check returns the original string.
closed, stays_valid, emits, joins, stores, holds_sol, writes_balance,
routes_sol, and stored stay off the row.
The check returns joins, emitted, reason_listed, reasons_open,
signal_required, valid, holds_sol, writes_balance, routes_sol, and stored
on an accepted reading.
It does not return closed, stays_valid, or emits.
emitted is false and stays on the row.
reasons_open is true and stays on the row.
signal_required is false and stays on the row.
valid is false and stays on the row.
reason_listed stays on the row.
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
It does not end the subscription.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_host_events import (
    ObservationError,
    check_plugin_on_subscription_terminated,
)

_TABLE = "live_plugin_host_termination"
_KIND = "plugin_host_event"
_EVENT = "plugin.on_subscription_terminated"
_OFF = (
    "closed",
    "stays_valid",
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
CREATE TABLE IF NOT EXISTS live_plugin_host_termination (
    kind TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    reason_listed INTEGER NOT NULL,
    reasons_open INTEGER NOT NULL,
    signal_required INTEGER NOT NULL,
    valid INTEGER NOT NULL,
    emitted INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (subscription_id, reason)
)
"""

_INSERT = """
INSERT INTO live_plugin_host_termination (
    kind,
    event_kind,
    subscription_id,
    reason,
    reason_listed,
    reasons_open,
    signal_required,
    valid,
    emitted,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    event_kind,
    subscription_id,
    reason,
    reason_listed,
    reasons_open,
    signal_required,
    valid,
    emitted,
    accepted,
    readable
FROM live_plugin_host_termination
WHERE subscription_id = ? AND reason = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_host_termination table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_host_termination_no_update",
        """
        CREATE TRIGGER live_plugin_host_termination_no_update
        BEFORE UPDATE ON live_plugin_host_termination
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_host_termination_no_delete",
        """
        CREATE TRIGGER live_plugin_host_termination_no_delete
        BEFORE DELETE ON live_plugin_host_termination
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


def _subscription(accepted: dict[str, object]) -> str:
    if "subscription_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["subscription_id"]
    if type(value) is not str or value.strip() == "":
        raise ObservationError("history_rewrite")
    return value


def _reason(accepted: dict[str, object]) -> str:
    if "reason" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["reason"]
    if type(value) is not str or value.strip() == "":
        raise ObservationError("history_rewrite")
    return value


def _listed(accepted: dict[str, object]) -> int:
    if "reason_listed" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["reason_listed"]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    if value is True:
        return 1
    return 0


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


def _termination_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _event_kind(accepted),
        _subscription(accepted),
        _reason(accepted),
        _listed(accepted),
        _true_bit(accepted, "reasons_open"),
        _false_bit(accepted, "signal_required"),
        _false_bit(accepted, "valid"),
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


def store_plugin_on_subscription_terminated(
    conn: sqlite3.Connection,
    *,
    subscription_id: object,
    reason: object,
    closed: object = False,
    signal_required: object = False,
    stays_valid: object = False,
    emits: object = False,
    joins: object = False,
    stores: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same pair does not write again."""
    accepted = check_plugin_on_subscription_terminated(
        subscription_id=subscription_id,
        reason=reason,
        closed=closed,
        signal_required=signal_required,
        stays_valid=stays_valid,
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
    key = _termination_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
