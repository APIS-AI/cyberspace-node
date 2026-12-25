"""Store one live parcel permission after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A parcel permission is written only after check_parcel_permission accepts it.
This module does not copy those rules.
Authority is one group role key. The keys stay separate.
Owner, group owner, group admin, node owner, and room.edit do not supply a key.
There is no per-user builder list.
The same action does not write again.
A different key or a merged flag for that action is history_rewrite and leaves the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_permission import ParcelPermissionError, check_parcel_permission

_TABLE = "live_parcel_permission"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_parcel_permission (
    action TEXT PRIMARY KEY,
    permission_key TEXT NOT NULL,
    merged INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_parcel_permission (
    action, permission_key, merged
) VALUES (?, ?, ?)
"""

_READ = """
SELECT action, permission_key, merged
FROM live_parcel_permission
WHERE action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_parcel_permission table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_parcel_permission_no_update",
        """
        CREATE TRIGGER live_parcel_permission_no_update
        BEFORE UPDATE ON live_parcel_permission
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_parcel_permission_no_delete",
        """
        CREATE TRIGGER live_parcel_permission_no_delete
        BEFORE DELETE ON live_parcel_permission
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


def _bit(value: object) -> int:
    if value is True:
        return 1
    return 0


def _fetch(conn: sqlite3.Connection, action: object) -> tuple[object, ...] | None:
    if type(action) is not str or action == "":
        return None
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (action,)).fetchone()


def _same(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[0] == accepted["action"]
        and row[1] == accepted["key"]
        and row[2] == _bit(accepted["merged"])
    )


def store_parcel_permission(
    conn: sqlite3.Connection,
    *,
    action: str,
    role_keys: object,
    direct_user_grant: bool = False,
    actor_is_owner: bool = False,
    actor_is_group_owner: bool = False,
    actor_is_node_owner: bool = False,
    has_room_edit: bool = False,
    has_group_admin: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one parcel permission. The same action does not write again."""
    accepted = check_parcel_permission(
        action=action,
        role_keys=role_keys,
        direct_user_grant=direct_user_grant,
        actor_is_owner=actor_is_owner,
        actor_is_group_owner=actor_is_group_owner,
        actor_is_node_owner=actor_is_node_owner,
        has_room_edit=has_room_edit,
        has_group_admin=has_group_admin,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    stored = _fetch(conn, accepted["action"])
    if stored is not None:
        if _same(stored, accepted):
            return accepted
        raise ParcelPermissionError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            accepted["action"],
            accepted["key"],
            _bit(accepted["merged"]),
        ),
    )
    return accepted
