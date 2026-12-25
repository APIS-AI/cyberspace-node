"""Store one live parcel reshape after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A parcel reshape is written only after check_parcel_reshape accepts it.
This module does not copy those rules.
The row records the action and that it was allowed.
Delete, move, and resize are allowed only when the parcel is not rented.
A rented parcel writes nothing.
The same action does not write again.
A different allowed fact is history_rewrite and leaves the row.
An action that is not a str is not stored.
The rental flag and a hold settlement stay off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
The entry reshape store stays as it is.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_mutation import ParcelMutationError, check_parcel_reshape

_TABLE = "live_parcel_reshape"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_parcel_reshape (
    action TEXT NOT NULL,
    allowed INTEGER NOT NULL,
    PRIMARY KEY (action)
)
"""

_INSERT = """
INSERT INTO live_parcel_reshape (
    action, allowed
) VALUES (?, ?)
"""

_READ = """
SELECT action, allowed
FROM live_parcel_reshape
WHERE action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_parcel_reshape table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_parcel_reshape_no_update",
        """
        CREATE TRIGGER live_parcel_reshape_no_update
        BEFORE UPDATE ON live_parcel_reshape
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_parcel_reshape_no_delete",
        """
        CREATE TRIGGER live_parcel_reshape_no_delete
        BEFORE DELETE ON live_parcel_reshape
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


def _action(value: object) -> str | None:
    if type(value) is str:
        return value
    return None


def _fetch(conn: sqlite3.Connection, action: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (action,)).fetchone()


def _same(row: tuple[object, ...], action: str, allowed: int) -> bool:
    return row[0] == action and row[1] == allowed


def store_parcel_reshape(
    conn: sqlite3.Connection,
    *,
    rental_active: bool,
    action: str,
    lamports: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one parcel reshape. The same action does not write again."""
    accepted = check_parcel_reshape(
        rental_active=rental_active,
        action=action,
        lamports=lamports,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    name = _action(accepted["action"])
    if name is None:
        return accepted
    if accepted["allowed"] is not True or accepted["settles_hold"] is not False:
        raise ParcelMutationError("history_rewrite")
    stored = _fetch(conn, name)
    if stored is not None:
        if _same(stored, name, 1):
            return accepted
        raise ParcelMutationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (name, 1))
    return accepted
