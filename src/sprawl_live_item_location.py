"""Store a live node spawn or a live node return after its check accepts it.

The node runtime reaches this store through sprawl_live_records.
A spawn or a return is written only after its check accepts it.
This module does not copy those rules.
The owner on a stored row stays. A return puts that row in avatar inventory.
A missing row writes nothing. A refusal writes nothing.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_location import (
    ItemLocationError,
    check_node_return,
    check_node_spawn,
)

_TABLE = "live_item_location"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_item_location (
    item_id TEXT PRIMARY KEY,
    owner_subject_id TEXT NOT NULL,
    actor_subject_id TEXT NOT NULL,
    location_type TEXT NOT NULL,
    location_ref TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    actor_is_owner INTEGER NOT NULL,
    has_permission INTEGER NOT NULL,
    mode TEXT NOT NULL DEFAULT '',
    actor_role TEXT NOT NULL DEFAULT '',
    owner_filter TEXT NOT NULL DEFAULT ''
)
"""

_INSERT = """
INSERT INTO live_item_location (
    item_id, owner_subject_id, actor_subject_id, location_type,
    location_ref, lifecycle, actor_is_owner, has_permission
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT item_id, owner_subject_id, actor_subject_id, location_type,
       location_ref, lifecycle, actor_is_owner, has_permission,
       mode, actor_role, owner_filter
FROM live_item_location
WHERE item_id = ?
"""

_UPDATE = """
UPDATE live_item_location
SET actor_subject_id = ?,
    location_type = ?,
    location_ref = ?,
    lifecycle = ?,
    actor_is_owner = ?,
    has_permission = ?,
    mode = ?,
    actor_role = ?,
    owner_filter = ?
WHERE item_id = ?
  AND owner_subject_id = ?
"""

_RETURN = """
UPDATE live_item_location
SET location_type = ?,
    location_ref = ?,
    mode = ?,
    actor_role = ?,
    owner_filter = ?
WHERE item_id = ?
  AND owner_subject_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_location table and no other table."""
    conn.execute(_CREATE)
    _ensure_return_columns(conn)


def _table_exists(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (_TABLE,),
    ).fetchone()
    return found is not None


def _ensure_return_columns(conn: sqlite3.Connection) -> None:
    if not _table_exists(conn):
        return
    have = {row[1] for row in conn.execute(f"PRAGMA table_info({_TABLE})")}
    if "mode" not in have:
        conn.execute(
            "ALTER TABLE live_item_location ADD COLUMN mode TEXT NOT NULL DEFAULT ''"
        )
    if "actor_role" not in have:
        conn.execute(
            "ALTER TABLE live_item_location "
            "ADD COLUMN actor_role TEXT NOT NULL DEFAULT ''"
        )
    if "owner_filter" not in have:
        conn.execute(
            "ALTER TABLE live_item_location "
            "ADD COLUMN owner_filter TEXT NOT NULL DEFAULT ''"
        )


def _fetch(conn: sqlite3.Connection, item_id: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    _ensure_return_columns(conn)
    return conn.execute(_READ, (item_id,)).fetchone()


def _flag(value: object) -> int:
    return 1 if value is True else 0


def _same(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[0] == accepted["item_id"]
        and row[1] == accepted["owner_subject_id"]
        and row[2] == accepted["actor_subject_id"]
        and row[3] == accepted["location_type"]
        and row[4] == accepted["location_ref"]
        and row[5] == accepted["lifecycle"]
        and row[6] == _flag(accepted["actor_is_owner"])
        and row[7] == _flag(accepted["has_permission"])
    )


def _insert(conn: sqlite3.Connection, accepted: dict[str, object]) -> None:
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            accepted["item_id"],
            accepted["owner_subject_id"],
            accepted["actor_subject_id"],
            accepted["location_type"],
            accepted["location_ref"],
            accepted["lifecycle"],
            _flag(accepted["actor_is_owner"]),
            _flag(accepted["has_permission"]),
        ),
    )


def _move(conn: sqlite3.Connection, row: tuple[object, ...], accepted: dict[str, object]) -> None:
    cursor = conn.execute(
        _UPDATE,
        (
            accepted["actor_subject_id"],
            accepted["location_type"],
            accepted["location_ref"],
            accepted["lifecycle"],
            _flag(accepted["actor_is_owner"]),
            _flag(accepted["has_permission"]),
            "",
            "",
            "",
            row[0],
            row[1],
        ),
    )
    if cursor.rowcount != 1:
        raise ItemLocationError("record_missing")


def _same_return(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[1] == accepted["owner_subject_id"]
        and row[3] == accepted["location_type"]
        and row[4] == accepted["location_ref"]
        and row[8] == accepted["mode"]
        and row[9] == accepted["actor_role"]
        and row[10] == accepted["owner_filter"]
    )


def _apply_return(
    conn: sqlite3.Connection,
    row: tuple[object, ...],
    accepted: dict[str, object],
) -> None:
    cursor = conn.execute(
        _RETURN,
        (
            accepted["location_type"],
            accepted["location_ref"],
            accepted["mode"],
            accepted["actor_role"],
            accepted["owner_filter"],
            row[0],
            row[1],
        ),
    )
    if cursor.rowcount != 1:
        raise ItemLocationError("record_missing")


def store_node_spawn(
    conn: sqlite3.Connection,
    *,
    item_id: str,
    owner_subject_id: str,
    actor_subject_id: str,
    to_location_type: str,
    location_ref: str,
    actor_is_owner: bool,
    has_permission: bool,
    lifecycle: str,
) -> dict[str, object]:
    """Place an item in a room or a booth. The stored owner stays."""
    accepted = check_node_spawn(
        item_id=item_id,
        owner_subject_id=owner_subject_id,
        actor_subject_id=actor_subject_id,
        to_location_type=to_location_type,
        location_ref=location_ref,
        actor_is_owner=actor_is_owner,
        has_permission=has_permission,
        lifecycle=lifecycle,
    )
    stored_id = accepted["item_id"]
    if type(stored_id) is not str:
        raise ItemLocationError("id_missing")
    stored = _fetch(conn, stored_id)
    if stored is None:
        _insert(conn, accepted)
        return accepted
    if stored[1] != accepted["owner_subject_id"]:
        raise ItemLocationError("ownership_changed")
    if _same(stored, accepted):
        return accepted
    _move(conn, stored, accepted)
    return accepted


def store_node_return(
    conn: sqlite3.Connection,
    *,
    item_id: str,
    owner_subject_id: str,
    mode: str,
    actor_role: str,
    location_ref: str,
    owner_filter: str = "",
) -> dict[str, object]:
    """Put the item back in the owner's avatar inventory. The stored owner stays."""
    accepted = check_node_return(
        item_id=item_id,
        owner_subject_id=owner_subject_id,
        mode=mode,
        actor_role=actor_role,
        location_ref=location_ref,
        owner_filter=owner_filter,
    )
    stored_id = accepted["item_id"]
    if type(stored_id) is not str:
        raise ItemLocationError("id_missing")
    stored = _fetch(conn, stored_id)
    if stored is None:
        raise ItemLocationError("record_missing")
    if stored[1] != accepted["owner_subject_id"]:
        raise ItemLocationError("ownership_changed")
    if _same_return(stored, accepted):
        return accepted
    _apply_return(conn, stored, accepted)
    return accepted
