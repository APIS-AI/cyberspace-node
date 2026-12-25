"""Store one live parcel access after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An admission is written only after check_parcel_access accepts it.
This module does not copy those rules.
The row records the user and whether that admission was private.
A staff grant and group membership do not admit anyone.
A whitelist makes the parcel private.
The same user does not write again.
A different privacy or override for that user is history_rewrite and leaves the row.
The access lists are not stored. Audio bleed is a separate check.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_access import ParcelAccessError, check_parcel_access

_TABLE = "live_parcel_access"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_parcel_access (
    user_id TEXT PRIMARY KEY,
    private INTEGER NOT NULL,
    admitted INTEGER NOT NULL,
    staff_override INTEGER NOT NULL,
    group_is_topology INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_parcel_access (
    user_id, private, admitted, staff_override, group_is_topology
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT user_id, private, admitted, staff_override, group_is_topology
FROM live_parcel_access
WHERE user_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_parcel_access table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_parcel_access_no_update",
        """
        CREATE TRIGGER live_parcel_access_no_update
        BEFORE UPDATE ON live_parcel_access
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_parcel_access_no_delete",
        """
        CREATE TRIGGER live_parcel_access_no_delete
        BEFORE DELETE ON live_parcel_access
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


def _fetch(conn: sqlite3.Connection, user_id: object) -> tuple[object, ...] | None:
    if user_id is None or user_id == "":
        return None
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (user_id,)).fetchone()


def _same(
    row: tuple[object, ...],
    user_id: object,
    accepted: dict[str, object],
) -> bool:
    return (
        row[0] == user_id
        and row[1] == _bit(accepted["private"])
        and row[2] == _bit(accepted["admitted"])
        and row[3] == _bit(accepted["staff_override"])
        and row[4] == _bit(accepted["group_is_topology"])
    )


def store_parcel_access(
    conn: sqlite3.Connection,
    *,
    user_id: str,
    whitelist: object,
    blacklist: object,
    staff_grant: bool = False,
    group_member: bool = False,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one admission. The same user does not write again."""
    accepted = check_parcel_access(
        user_id=user_id,
        whitelist=whitelist,
        blacklist=blacklist,
        staff_grant=staff_grant,
        group_member=group_member,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    stored = _fetch(conn, user_id)
    if stored is not None:
        if _same(stored, user_id, accepted):
            return accepted
        raise ParcelAccessError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            user_id,
            _bit(accepted["private"]),
            _bit(accepted["admitted"]),
            _bit(accepted["staff_override"]),
            _bit(accepted["group_is_topology"]),
        ),
    )
    return accepted
