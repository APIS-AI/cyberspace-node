"""Store one live plugin host deferral after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin host deferral is written only after check_plugin_host_deferral
accepts it.
This module does not copy those rules.
The check returns kind plugin_host_deferral, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin host error row.
The check has an item.
That is the row.
This store does not add a plugin id, a node id, or a user id.
This store does not implement the deferral.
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
deferred, v1, and balance stay on the row and are not the key.
A different one of those for the same item is history_rewrite and leaves
the row.
deferred is true on every row.
v1 is false.
balance is false.
The returned balance bit stays on the row.
It is not a balance this store holds.
There is no lamport column.
implements, later_payment, holds_sol, writes_balance, routes_sol, and stored
stay off the row.
The check returns deferred, v1, balance, holds_sol, writes_balance,
routes_sol, and stored on an accepted reading.
It does not return implements or later_payment.
deferred is true and stays on the row.
v1 is false and stays on the row.
balance is false and stays on the row.
A missing holds_sol, writes_balance, routes_sol, or stored still records
the row.
One of those that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names an internal economy, plugin object semantics, or a fee
is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not implement the deferral and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_host_deferral import (
    ObservationError,
    check_plugin_host_deferral,
)

_TABLE = "live_plugin_host_deferral"
_KIND = "plugin_host_deferral"
_ITEMS = frozenset(
    {
        "poa_reputation",
        "marketplace_economics",
        "cross_node_federation",
        "plugin_relay_transport",
        "mandatory_alh",
        "full_ghosting",
        "upgrade_rollback",
    }
)
_OFF = (
    "closed",
    "implements",
    "later_payment",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_host_deferral (
    kind TEXT NOT NULL,
    item TEXT NOT NULL,
    deferred INTEGER NOT NULL,
    v1 INTEGER NOT NULL,
    balance INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (item)
)
"""

_INSERT = """
INSERT INTO live_plugin_host_deferral (
    kind,
    item,
    deferred,
    v1,
    balance,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    item,
    deferred,
    v1,
    balance,
    accepted,
    readable
FROM live_plugin_host_deferral
WHERE item = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_host_deferral table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_host_deferral_no_update",
        """
        CREATE TRIGGER live_plugin_host_deferral_no_update
        BEFORE UPDATE ON live_plugin_host_deferral
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_host_deferral_no_delete",
        """
        CREATE TRIGGER live_plugin_host_deferral_no_delete
        BEFORE DELETE ON live_plugin_host_deferral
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
    if type(value) is not str or value.strip() == "" or value not in _ITEMS:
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


def _deferral_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _item(accepted),
        _true_bit(accepted, "deferred"),
        _false_bit(accepted, "v1"),
        _false_bit(accepted, "balance"),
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


def store_plugin_host_deferral(
    conn: sqlite3.Connection,
    *,
    item: object,
    implements: object = False,
    balance: object = False,
    later_payment: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same item does not write again."""
    accepted = check_plugin_host_deferral(
        item=item,
        implements=implements,
        balance=balance,
        later_payment=later_payment,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _deferral_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
