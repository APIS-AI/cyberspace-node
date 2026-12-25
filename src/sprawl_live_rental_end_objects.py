"""Store one live rental-end return after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A rental-end return is written only after check_rental_end_objects accepts it.
This module does not copy those rules.
The row records the renter and the returned object ids.
Walls and objects that belong to someone else stay off the row.
A missing renter writes nothing.
The same renter and the same ids do not write again.
A different id list for that renter is history_rewrite and leaves the row.
An object id that is not a str is not stored.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_parcel_objects import ParcelObjectError, check_rental_end_objects

_TABLE = "live_rental_end_objects"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_rental_end_objects (
    renter_id TEXT NOT NULL,
    returned_object_ids TEXT NOT NULL,
    PRIMARY KEY (renter_id)
)
"""

_INSERT = """
INSERT INTO live_rental_end_objects (
    renter_id, returned_object_ids
) VALUES (?, ?)
"""

_READ = """
SELECT renter_id, returned_object_ids
FROM live_rental_end_objects
WHERE renter_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_rental_end_objects table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_rental_end_objects_no_update",
        """
        CREATE TRIGGER live_rental_end_objects_no_update
        BEFORE UPDATE ON live_rental_end_objects
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_rental_end_objects_no_delete",
        """
        CREATE TRIGGER live_rental_end_objects_no_delete
        BEFORE DELETE ON live_rental_end_objects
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


def _ids(raw: object) -> list[str] | None:
    if type(raw) is not list:
        return None
    found: list[str] = []
    for item in raw:
        if type(item) is not str:
            return None
        found.append(item)
    return found


def _encoded(ids: list[str]) -> str:
    return json.dumps(ids, separators=(",", ":"))


def _loaded(raw: object) -> list[str] | None:
    if type(raw) is not str:
        return None
    try:
        loaded = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return _ids(loaded)


def _fetch(conn: sqlite3.Connection, renter_id: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (renter_id,)).fetchone()


def _same(row: tuple[object, ...], renter_id: str, ids: list[str]) -> bool:
    return row[0] == renter_id and _loaded(row[1]) == ids


def store_rental_end_objects(
    conn: sqlite3.Connection,
    *,
    renter_id: str,
    objects: list[dict[str, object]],
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one rental-end return. The same renter and ids do not write again."""
    accepted = check_rental_end_objects(
        renter_id=renter_id,
        objects=objects,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if type(renter_id) is not str or renter_id == "":
        return accepted
    ids = _ids(accepted["returned_object_ids"])
    if ids is None:
        return accepted
    stored = _fetch(conn, renter_id)
    if stored is not None:
        if _same(stored, renter_id, ids):
            return accepted
        raise ParcelObjectError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (renter_id, _encoded(ids)))
    return accepted
