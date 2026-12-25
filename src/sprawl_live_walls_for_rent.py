"""Store one live walls-for-rent observation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
Walls for rent are written only after check_walls_for_rent accepts them.
This module does not copy those rules.
The row records the action, the field, and that it was not a wall object.
While the walls are locked, thickness, bounds, boundary, create, delete,
archive, complete, and a wall object write nothing.
Title, purpose, privacy, chat binding, map visibility, entry, collision,
presence, and chat stay available.
Another object stays available, and that accepted action is stored.
An empty room list is not a lock, and that refusal writes nothing.
When the walls are not locked, the accepted action is stored.
The same action and field do not write again.
A different wall-object fact is history_rewrite and leaves the row.
An action that is not a str is not stored.
A field that is present and is not a str is not stored.
An omitted field is stored as JSON null.
A wall-object flag that is not a bool is not stored.
The room list, the lock flag, and a hold settlement stay off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_parcel_mutation import ParcelMutationError, check_walls_for_rent

_TABLE = "live_walls_for_rent"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_walls_for_rent (
    action TEXT NOT NULL,
    field TEXT NOT NULL,
    wall_object INTEGER NOT NULL,
    PRIMARY KEY (action, field)
)
"""

_INSERT = """
INSERT INTO live_walls_for_rent (
    action, field, wall_object
) VALUES (?, ?, ?)
"""

_READ = """
SELECT action, field, wall_object
FROM live_walls_for_rent
WHERE action = ? AND field = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_walls_for_rent table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_walls_for_rent_no_update",
        """
        CREATE TRIGGER live_walls_for_rent_no_update
        BEFORE UPDATE ON live_walls_for_rent
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_walls_for_rent_no_delete",
        """
        CREATE TRIGGER live_walls_for_rent_no_delete
        BEFORE DELETE ON live_walls_for_rent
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


def _field_text(value: object) -> str | None:
    if value is None or type(value) is str:
        return json.dumps(value)
    return None


def _fetch(
    conn: sqlite3.Connection, action: str, field: str
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (action, field)).fetchone()


def _same(row: tuple[object, ...], action: str, field: str, wall_object: int) -> bool:
    return row[0] == action and row[1] == field and row[2] == wall_object


def store_walls_for_rent(
    conn: sqlite3.Connection,
    *,
    walls_locked: bool,
    rooms_named: list[str],
    action: str,
    field: str | None = None,
    lamports: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one walls-for-rent observation. The same action and field do not write again."""
    accepted = check_walls_for_rent(
        walls_locked=walls_locked,
        rooms_named=rooms_named,
        action=action,
        field=field,
        lamports=lamports,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    name = _text(accepted["action"])
    named = _field_text(accepted["field"])
    wall_object = accepted["wall_object"]
    if name is None or named is None or type(wall_object) is not bool:
        return accepted
    if accepted["allowed"] is not True or accepted["settles_hold"] is not False:
        raise ParcelMutationError("history_rewrite")
    flag = 1 if wall_object else 0
    stored = _fetch(conn, name, named)
    if stored is not None:
        if _same(stored, name, named, flag):
            return accepted
        raise ParcelMutationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (name, named, flag))
    return accepted
