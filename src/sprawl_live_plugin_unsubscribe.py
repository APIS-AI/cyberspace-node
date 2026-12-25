"""Store one live plugin unsubscribe after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin unsubscribe is written only after check_plugin_unsubscribe
accepts it.
This module does not copy those rules.
The check returns kind plugin_unsubscribe, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin signal naming row.
The check has a plugin id and a subscription id.
Those are the row.
This store does not add a node id or a user id.
The subscription id stays on the row.
This store does not remove the subscription.
One reading is one plugin and one subscription.
Uniqueness is plugin_id and subscription_id.
The same pair does not write again.
Another subscription is another row.
Another plugin is another row.
Neither is ever NULL.
reason and resident stay on the row and are not the key.
A different reason or resident bit for the same pair is history_rewrite
and leaves the row.
The reasons are cleanup, permission_change, and disable.
resident is true on every row.
A one-shot session, resident false, is unsupported_op and writes nothing.
The check does not remove the subscription.
This store does not remove it.
It does not join.
The row records kind, plugin_id, subscription_id, reason, and resident,
plus the accepted bit and that the row is readable.
The bools are integers.
reason is text and is never empty.
A missing kind still records the row.
A plain kind of plugin_unsubscribe is the same row.
A kind that is not plugin_unsubscribe is history_rewrite.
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
A missing reason, an empty reason, or a reason whose type is not str is
history_rewrite.
A returned reason that is not cleanup, permission_change, or disable is
history_rewrite.
A string subclass of a reason is history_rewrite.
resident missing records as true.
False, or a value that is not a bool, is history_rewrite.
The check uses type is str and type is bool.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: removes false, joins false,
stores false, holds_sol false, writes_balance false, and routes_sol false.
plugin_id, subscription_id, resident, and reason have no defaults.
The store passes them through.
removes, joins, removed, stores, holds_sol, writes_balance, routes_sol,
and stored stay off the row.
The check returns joins, removed, holds_sol, writes_balance, routes_sol,
and stored false on an accepted reading.
It does not return removes or stores.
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
It does not remove the subscription and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_unsubscribe import ObservationError, check_plugin_unsubscribe

_TABLE = "live_plugin_unsubscribe"
_KIND = "plugin_unsubscribe"
_REASONS = frozenset({"cleanup", "permission_change", "disable"})
_OFF = (
    "removes",
    "joins",
    "removed",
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
CREATE TABLE IF NOT EXISTS live_plugin_unsubscribe (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    subscription_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    resident INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id, subscription_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_unsubscribe (
    kind,
    plugin_id,
    subscription_id,
    reason,
    resident,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    subscription_id,
    reason,
    resident,
    accepted,
    readable
FROM live_plugin_unsubscribe
WHERE plugin_id = ? AND subscription_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_unsubscribe table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_unsubscribe_no_update",
        """
        CREATE TRIGGER live_plugin_unsubscribe_no_update
        BEFORE UPDATE ON live_plugin_unsubscribe
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_unsubscribe_no_delete",
        """
        CREATE TRIGGER live_plugin_unsubscribe_no_delete
        BEFORE DELETE ON live_plugin_unsubscribe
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


def _reason(accepted: dict[str, object]) -> str:
    if "reason" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["reason"]
    if type(value) is not str or value not in _REASONS:
        raise ObservationError("history_rewrite")
    return value


def _true_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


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


def _unsubscribe_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _present(accepted, "plugin_id"),
        _present(accepted, "subscription_id"),
        _reason(accepted),
        _true_bit(accepted, "resident"),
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


def store_plugin_unsubscribe(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    subscription_id: object,
    resident: object,
    reason: object,
    removes: object = False,
    joins: object = False,
    stores: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same pair does not write again."""
    accepted = check_plugin_unsubscribe(
        plugin_id=plugin_id,
        subscription_id=subscription_id,
        resident=resident,
        reason=reason,
        removes=removes,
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
    key = _unsubscribe_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
