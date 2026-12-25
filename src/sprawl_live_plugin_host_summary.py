"""Store one live plugin host summary after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin host summary is written only after check_plugin_host_summary
accepts it.
This module does not copy those rules.
The check returns kind plugin_host_summary, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin host deferral row.
The check has an item.
That is the row.
This store does not add a plugin id, a node id, or a user id.
This store does not add a surface.
It does not call check_plugin_host_deferral.
It does not call check_plugin_host_error.
It does not call check_plugin_on_disable.
It does not call check_plugin_on_permission_revoked.
It does not call check_plugin_on_subscription_terminated.
Those readings are already stored.
They are not this row.
One reading is one item.
Uniqueness is item.
The same item does not write again.
Another item is another row.
A primary key on item is fine.
item is never NULL and never empty.
An item of only spaces is not a row.
An item with surrounding spaces is not a row.
narrow, adds_surface, and future stay on the row and are not the key.
A different one of those for the same item is history_rewrite and leaves
the row.
narrow is true on every row.
adds_surface is false.
future is false.
The check returns items and sections.
Those stay off the row.
items is the catalog.
sections is 4-12.
They are not a second item.
joins stays off the row.
The store does not join.
narrow is not a column named balance.
There is no lamport column and no fee column and no balance column.
joins, items, sections, holds_sol, writes_balance, routes_sol, and stored
stay off the row.
The check returns joins, narrow, adds_surface, future, items, sections,
holds_sol, writes_balance, routes_sol, and stored on an accepted reading.
It does not return carries_future or denies_narrow.
narrow is true and stays on the row.
adds_surface is false and stays on the row.
future is false and stays on the row.
joins is false and stays off the row.
A missing holds_sol, writes_balance, routes_sol, or stored still records
the row.
One of those that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
A false joins flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not add a surface and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_host_summary import (
    ObservationError,
    check_plugin_host_summary,
)

_TABLE = "live_plugin_host_summary"
_KIND = "plugin_host_summary"
_ITEMS = frozenset(
    {
        "scoped signal subscriptions",
        "buffered event intake",
        "inspect surfaces",
        "declared action execution",
        "plugin-local storage",
        "explicit permissions",
        "trust-tier visibility",
        "lifecycle and termination events",
    }
)
_OFF = (
    "joins",
    "carries_future",
    "denies_narrow",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_host_summary (
    kind TEXT NOT NULL,
    item TEXT NOT NULL,
    narrow INTEGER NOT NULL,
    adds_surface INTEGER NOT NULL,
    future INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (item)
)
"""

_INSERT = """
INSERT INTO live_plugin_host_summary (
    kind,
    item,
    narrow,
    adds_surface,
    future,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item,
    narrow,
    adds_surface,
    future,
    accepted,
    readable
FROM live_plugin_host_summary
WHERE item = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_host_summary table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_host_summary_no_update",
        """
        CREATE TRIGGER live_plugin_host_summary_no_update
        BEFORE UPDATE ON live_plugin_host_summary
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_host_summary_no_delete",
        """
        CREATE TRIGGER live_plugin_host_summary_no_delete
        BEFORE DELETE ON live_plugin_host_summary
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


def _item(accepted: dict[str, object]) -> str:
    if "item" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["item"]
    if (
        type(value) is not str
        or value == ""
        or value.strip() != value
        or value.strip() == ""
        or value not in _ITEMS
    ):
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


def _summary_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _item(accepted),
        _true_bit(accepted, "narrow"),
        _false_bit(accepted, "adds_surface"),
        _false_bit(accepted, "future"),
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


def store_plugin_host_summary(
    conn: sqlite3.Connection,
    *,
    item: object,
    adds_surface: object = False,
    carries_future: object = False,
    denies_narrow: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same item does not write again."""
    accepted = check_plugin_host_summary(
        item=item,
        adds_surface=adds_surface,
        carries_future=carries_future,
        denies_narrow=denies_narrow,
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
    key = _summary_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
