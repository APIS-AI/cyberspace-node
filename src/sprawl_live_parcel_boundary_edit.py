"""Store one live parcel boundary edit after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A boundary edit is written only after check_parcel_boundary_edit accepts it.
This module does not copy those rules.
The row records the action, the actor, the key, that the key was not
granted, and that it was not applied.
Add and remove are allowed only when the parcel is not rented and not listed.
An empty room list stores the action anyway.
The actor does not change the decision.
The same action and actor do not write again.
A different key, grant, or applied fact is history_rewrite and leaves the row.
An action that is not a str is not stored.
An actor that is not a str is not stored.
A key that is not a str is not stored.
A grant flag that is not a bool is not stored.
An applied flag that is not a bool is not stored.
The room list, the rental flag, the listing flag, the cells, and a hold
settlement stay off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_mutation import ParcelMutationError, check_parcel_boundary_edit

_TABLE = "live_parcel_boundary_edit"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_parcel_boundary_edit (
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    "key" TEXT NOT NULL,
    granted INTEGER NOT NULL,
    applied INTEGER NOT NULL,
    PRIMARY KEY (action, actor)
)
"""

_INSERT = """
INSERT INTO live_parcel_boundary_edit (
    action, actor, "key", granted, applied
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT action, actor, "key", granted, applied
FROM live_parcel_boundary_edit
WHERE action = ? AND actor = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_parcel_boundary_edit table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_parcel_boundary_edit_no_update",
        """
        CREATE TRIGGER live_parcel_boundary_edit_no_update
        BEFORE UPDATE ON live_parcel_boundary_edit
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_parcel_boundary_edit_no_delete",
        """
        CREATE TRIGGER live_parcel_boundary_edit_no_delete
        BEFORE DELETE ON live_parcel_boundary_edit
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


def _text(value: object) -> str | None:
    if type(value) is str:
        return value
    return None


def _fetch(
    conn: sqlite3.Connection, action: str, actor: str
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (action, actor)).fetchone()


def _same(
    row: tuple[object, ...],
    action: str,
    actor: str,
    key: str,
    granted: int,
    applied: int,
) -> bool:
    return (
        row[0] == action
        and row[1] == actor
        and row[2] == key
        and row[3] == granted
        and row[4] == applied
    )


def store_parcel_boundary_edit(
    conn: sqlite3.Connection,
    *,
    rental_active: bool,
    for_rent: bool,
    rooms_named: list[str],
    action: str,
    actor: str,
    lamports: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one boundary edit. The same action and actor do not write again."""
    accepted = check_parcel_boundary_edit(
        rental_active=rental_active,
        for_rent=for_rent,
        rooms_named=rooms_named,
        action=action,
        actor=actor,
        lamports=lamports,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    name = _text(accepted["action"])
    who = _text(accepted["actor"])
    key = _text(accepted["key"])
    granted = accepted["granted"]
    applied = accepted["applied"]
    if (
        name is None
        or who is None
        or key is None
        or type(granted) is not bool
        or type(applied) is not bool
    ):
        return accepted
    if accepted["allowed"] is not True or accepted["settles_hold"] is not False:
        raise ParcelMutationError("history_rewrite")
    grant_flag = 1 if granted else 0
    applied_flag = 1 if applied else 0
    stored = _fetch(conn, name, who)
    if stored is not None:
        if _same(stored, name, who, key, grant_flag, applied_flag):
            return accepted
        raise ParcelMutationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (name, who, key, grant_flag, applied_flag))
    return accepted
