"""Store one live commerce-registry claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_commerce_registry accepts it.
This module does not copy those rules.
The commerce registry is the retired server ledger. It is not the payment
path. There is no internal economy.
The row records the kind, that this is not a payment path, that commerce
is not a balance, and that the row is readable.
Accounts, balances, transfers, and escrow stay off the row.
The check does not return them.
The same claim does not write again.
A different payment-path bit, commerce-is-balance bit, or readable bit
on that row is history_rewrite and leaves the row.
A kind that is not commerce registry returns without a write.
A payment-path bit that is not false is history_rewrite.
A commerce-is-balance bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A retired ledger claim, a dishonest flag, and a hold of SOL stay off
the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not create an account, a balance, a transfer, or an escrow.
It does not open a socket.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_commerce_registry import (
    ObservationError,
    check_commerce_registry,
)

_TABLE = "live_commerce_registry"
_KIND = "commerce_registry"
_QUIET = (
    "stored",
    "readable",
    "payment_path",
    "commerce_is_balance",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_commerce_registry (
    kind TEXT NOT NULL,
    payment_path INTEGER NOT NULL,
    commerce_is_balance INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_commerce_registry (
    kind, payment_path, commerce_is_balance, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, payment_path, commerce_is_balance, readable
FROM live_commerce_registry
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_commerce_registry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_commerce_registry_no_update",
        """
        CREATE TRIGGER live_commerce_registry_no_update
        BEFORE UPDATE ON live_commerce_registry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_commerce_registry_no_delete",
        """
        CREATE TRIGGER live_commerce_registry_no_delete
        BEFORE DELETE ON live_commerce_registry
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


def _storage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    payment_path = _bool_bit(accepted, "payment_path")
    commerce_is_balance = _bool_bit(accepted, "commerce_is_balance")
    readable = _bool_bit(accepted, "readable")
    if payment_path is not False:
        raise ObservationError("history_rewrite")
    if commerce_is_balance is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 0, 0, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_commerce_registry(
    conn: sqlite3.Connection,
    *,
    records_accounts: object = False,
    records_balances: object = False,
    records_transfers: object = False,
    records_escrow: object = False,
    payment_path: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_commerce_registry(
        records_accounts=records_accounts,
        records_balances=records_balances,
        records_transfers=records_transfers,
        records_escrow=records_escrow,
        payment_path=payment_path,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _storage_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
