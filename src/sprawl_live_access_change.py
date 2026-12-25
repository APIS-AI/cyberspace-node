"""Store one live access change after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An access change is written only after check_access_change accepts it.
This module does not copy those rules.
The row records the returned object ids, the steps, and that nothing
was committed.
The parcel owner and an active tenant stay off the row.
A return without a vault writes nothing.
The same returned ids, steps, and uncommitted fact do not write again.
A different step list or a committed fact for those ids is history_rewrite
and leaves the row.
An object id that is not a str is not stored.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_parcel_objects import ParcelObjectError, check_access_change

_TABLE = "live_access_change"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_access_change (
    returned_object_ids TEXT NOT NULL,
    steps TEXT NOT NULL,
    committed INTEGER NOT NULL,
    PRIMARY KEY (returned_object_ids)
)
"""

_INSERT = """
INSERT INTO live_access_change (
    returned_object_ids, steps, committed
) VALUES (?, ?, ?)
"""

_READ = """
SELECT returned_object_ids, steps, committed
FROM live_access_change
WHERE returned_object_ids = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_access_change table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_access_change_no_update",
        """
        CREATE TRIGGER live_access_change_no_update
        BEFORE UPDATE ON live_access_change
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_access_change_no_delete",
        """
        CREATE TRIGGER live_access_change_no_delete
        BEFORE DELETE ON live_access_change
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


def _strings(raw: object) -> list[str] | None:
    if type(raw) is not list:
        return None
    found: list[str] = []
    for item in raw:
        if type(item) is not str:
            return None
        found.append(item)
    return found


def _encoded(values: list[str]) -> str:
    return json.dumps(values, separators=(",", ":"))


def _loaded(raw: object) -> list[str] | None:
    if type(raw) is not str:
        return None
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return _strings(loaded)


def _fetch(conn: sqlite3.Connection, returned_object_ids: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (returned_object_ids,)).fetchone()


def _same(
    row: tuple[object, ...],
    returned_object_ids: str,
    steps: list[str],
) -> bool:
    return (
        row[0] == returned_object_ids
        and _loaded(row[1]) == steps
        and row[2] == 0
    )


def store_access_change(
    conn: sqlite3.Connection,
    *,
    ejected_user_ids: list[str],
    parcel_owner_id: str,
    tenant_id: str,
    rental_active: bool,
    objects: list[dict[str, object]],
    vault_ready: bool,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one access change. The same ids and steps do not write again."""
    accepted = check_access_change(
        ejected_user_ids=ejected_user_ids,
        parcel_owner_id=parcel_owner_id,
        tenant_id=tenant_id,
        rental_active=rental_active,
        objects=objects,
        vault_ready=vault_ready,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    ids = _strings(accepted["returned_object_ids"])
    steps = _strings(accepted["steps"])
    if ids is None or steps is None or accepted["committed"] is not False:
        return accepted
    encoded = _encoded(ids)
    stored = _fetch(conn, encoded)
    if stored is not None:
        if _same(stored, encoded, steps):
            return accepted
        raise ParcelObjectError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (encoded, _encoded(steps), 0))
    return accepted
