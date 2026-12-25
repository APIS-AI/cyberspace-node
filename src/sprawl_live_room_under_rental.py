"""Store one live room under a rental after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A room under a rental is written only after check_room_under_rental accepts it.
This module does not copy those rules.
The row records the action, the actor, and whether the lock is lifted.
While the rental is active, creating or editing a covered room writes nothing.
Presence, chat, and a person's own object stay available, with the lock down.
An empty room list is not a rental, and that accepted action is stored
with the lock down.
A room outside the list is not covered, and that accepted action is stored.
When the rental is over, the lock is lifted.
The same action and actor do not write again.
A different lock fact is history_rewrite and leaves the row.
An action that is not a str is not stored.
An actor that is not a str is not stored.
A lock flag that is not a bool is not stored.
The room list, the room id, and a hold settlement stay off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_mutation import ParcelMutationError, check_room_under_rental

_TABLE = "live_room_under_rental"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_room_under_rental (
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    lock_lifted INTEGER NOT NULL,
    PRIMARY KEY (action, actor)
)
"""

_INSERT = """
INSERT INTO live_room_under_rental (
    action, actor, lock_lifted
) VALUES (?, ?, ?)
"""

_READ = """
SELECT action, actor, lock_lifted
FROM live_room_under_rental
WHERE action = ? AND actor = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_room_under_rental table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_room_under_rental_no_update",
        """
        CREATE TRIGGER live_room_under_rental_no_update
        BEFORE UPDATE ON live_room_under_rental
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_room_under_rental_no_delete",
        """
        CREATE TRIGGER live_room_under_rental_no_delete
        BEFORE DELETE ON live_room_under_rental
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


def _same(row: tuple[object, ...], action: str, actor: str, lifted: int) -> bool:
    return row[0] == action and row[1] == actor and row[2] == lifted


def store_room_under_rental(
    conn: sqlite3.Connection,
    *,
    rental_active: bool,
    rooms_named: list[str],
    room_id: str,
    action: str,
    actor: str,
    lamports: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one room under a rental. The same action and actor do not write again."""
    accepted = check_room_under_rental(
        rental_active=rental_active,
        rooms_named=rooms_named,
        room_id=room_id,
        action=action,
        actor=actor,
        lamports=lamports,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    name = _text(accepted["action"])
    who = _text(accepted["actor"])
    lifted = accepted["lock_lifted"]
    if name is None or who is None or type(lifted) is not bool:
        return accepted
    if accepted["allowed"] is not True or accepted["settles_hold"] is not False:
        raise ParcelMutationError("history_rewrite")
    flag = 1 if lifted else 0
    stored = _fetch(conn, name, who)
    if stored is not None:
        if _same(stored, name, who, flag):
            return accepted
        raise ParcelMutationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (name, who, flag))
    return accepted
