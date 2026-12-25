"""Store one live subscription-gate claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_subscription_gate accepts it.
This module does not copy those rules.
The row records the kind, the channels the check delivers, and that the
row is readable.
The check returns the delivered channels, so those stay on the row.
The permitted list, the subscribed input, the hidden-only flag, the
balance-feed flag, and the kernel-dm flag stay off the row.
Uniqueness is the delivered channel sequence.
The same sequence does not write again.
A wider permitted list with the same subscription is the same row.
A different order is another row.
An empty subscription is a row.
A commerce channel is a row and is not a balance.
A different readable bit for that sequence is history_rewrite and leaves
the row.
A kind that is not a subscription gate returns without a write.
A delivered sequence that is missing, not a tuple, or not nonempty
strings is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a permitted list, a subscribed list, a hidden-only
flag, a balance feed, or a kernel direct message is history_rewrite.
A hidden-only gate, a balance feed, a kernel direct message, a channel
outside the permitted list, a bad channel list, a dishonest flag, and a
hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not subscribe a channel and it does not deliver an event.
It does not store a private key.
It does not read, write, or generate a private key.
Delivery is the subscribed tuple only.
A direct message is not a kernel verb.
A commerce channel is not a balance feed.
"""

from __future__ import annotations

import sqlite3

from sprawl_subscription_gate import (
    ObservationError,
    check_subscription_gate,
)

_TABLE = "live_subscription_gate"
_KIND = "subscription_gate"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "permitted",
    "subscribed",
    "hidden_only",
    "balance_feed",
    "kernel_dm",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_subscription_gate (
    kind TEXT NOT NULL,
    delivers TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, delivers)
)
"""

_INSERT = """
INSERT INTO live_subscription_gate (
    kind, delivers, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, delivers, readable
FROM live_subscription_gate
WHERE kind = ? AND delivers = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_subscription_gate table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_subscription_gate_no_update",
        """
        CREATE TRIGGER live_subscription_gate_no_update
        BEFORE UPDATE ON live_subscription_gate
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_subscription_gate_no_delete",
        """
        CREATE TRIGGER live_subscription_gate_no_delete
        BEFORE DELETE ON live_subscription_gate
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


def _encode(channels: object) -> str:
    """Keep each name in order.

    A length prefix stops one name from absorbing the next, including a
    name that contains a colon. An empty delivery is an empty text.
    """
    if type(channels) is not tuple:
        raise ObservationError("history_rewrite")
    parts: list[str] = []
    for name in channels:
        if type(name) is not str or name == "":
            raise ObservationError("history_rewrite")
        parts.append(f"{len(name)}:{name}")
    return "".join(parts)


def _gate_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    delivers = _encode(accepted.get("delivers"))
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, delivers, 1)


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


def store_subscription_gate(
    conn: sqlite3.Connection,
    *,
    permitted: object,
    subscribed: object,
    hidden_only: object = False,
    balance_feed: object = False,
    kernel_dm: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same delivery does not write again."""
    accepted = check_subscription_gate(
        permitted=permitted,
        subscribed=subscribed,
        hidden_only=hidden_only,
        balance_feed=balance_feed,
        kernel_dm=kernel_dm,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _gate_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
