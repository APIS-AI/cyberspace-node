"""Stored wall lock when a property is set for rent.

The node writes ``for_rent_listings``. It does not write ``parcel_rentals``
and it does not store parcel geometry. A listing that names no rooms is not
a lock. ``walls_locked`` on the room is the lock. A room named by a listing,
or by an active rental the caller passes in, stays locked. A room named by
neither does not.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any


class ForRentError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def replace_listing(
    conn: sqlite3.Connection,
    *,
    parcel_id: str,
    room_ids: list[str],
) -> list[str]:
    """Store the offer and return the rooms it names."""
    parcel_key = str(parcel_id or "").strip()
    rooms = _clean_ids(room_ids)
    if not parcel_key or not rooms:
        raise ForRentError("for_rent_invalid")
    _ensure(conn)
    taken: set[str] = set()
    for row in conn.execute(
        "SELECT room_ids_json FROM for_rent_listings WHERE parcel_id != ?",
        (parcel_key,),
    ):
        taken.update(_room_ids(row["room_ids_json"]))
    if taken.intersection(rooms):
        raise ForRentError("room_already_for_rent")
    conn.execute(
        """
        INSERT INTO for_rent_listings (parcel_id, room_ids_json, listed_at)
        VALUES (?, ?, ?)
        ON CONFLICT(parcel_id) DO UPDATE SET
            room_ids_json = excluded.room_ids_json,
            listed_at = excluded.listed_at
        """,
        (parcel_key, json.dumps(rooms), datetime.now(UTC).isoformat()),
    )
    return rooms


def clear_listing(conn: sqlite3.Connection, parcel_id: str) -> bool:
    parcel_key = str(parcel_id or "").strip()
    if not parcel_key:
        raise ForRentError("for_rent_invalid")
    if not _table_ready(conn):
        return False
    cursor = conn.execute(
        "DELETE FROM for_rent_listings WHERE parcel_id = ?",
        (parcel_key,),
    )
    return cursor.rowcount > 0


def sync(conn: sqlite3.Connection, rental_room_ids: set[str]) -> None:
    """Write ``walls_locked`` from the listing and the active rental rooms."""
    if not _has_column(conn):
        return
    wanted = set(listing_map(conn)) | {str(room).strip() for room in rental_room_ids if str(room).strip()}
    rows = conn.execute("SELECT room_id, walls_locked FROM rooms").fetchall()
    for row in rows:
        should = str(row["room_id"]) in wanted
        current = int(row["walls_locked"] or 0) == 1
        if should == current:
            continue
        conn.execute(
            "UPDATE rooms SET walls_locked = ? WHERE room_id = ?",
            (1 if should else 0, row["room_id"]),
        )


def walls_locked(conn: sqlite3.Connection, room_id: str) -> bool:
    room_key = str(room_id or "").strip()
    if not room_key:
        return False
    if _has_column(conn):
        row = conn.execute(
            "SELECT walls_locked FROM rooms WHERE room_id = ?",
            (room_key,),
        ).fetchone()
        if row is not None and int(row["walls_locked"] or 0) == 1:
            return True
    return room_key in listing_map(conn)


def create_blocked(conn: sqlite3.Connection, parcel_id: str) -> bool:
    named = [(parcel, rooms) for parcel, rooms in _listing_rows(conn) if rooms]
    if not named:
        return False
    named_parcel = str(parcel_id or "").strip()
    if not named_parcel:
        return True
    return any(named_parcel == parcel for parcel, _rooms in named)


def listing_map(conn: sqlite3.Connection) -> dict[str, str]:
    found: dict[str, str] = {}
    for parcel_id, rooms in _listing_rows(conn):
        for room_id in rooms:
            found.setdefault(room_id, parcel_id)
    return found


def _listing_rows(conn: sqlite3.Connection) -> list[tuple[str, list[str]]]:
    if not _table_ready(conn):
        return []
    rows: list[tuple[str, list[str]]] = []
    for row in conn.execute("SELECT parcel_id, room_ids_json FROM for_rent_listings"):
        parcel_id = str(row["parcel_id"] or "").strip()
        rooms = _room_ids(row["room_ids_json"])
        if parcel_id and rooms:
            rows.append((parcel_id, rooms))
    return rows


def _ensure(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS for_rent_listings (
            parcel_id TEXT PRIMARY KEY,
            room_ids_json TEXT NOT NULL,
            listed_at TEXT NOT NULL
        )
        """
    )


def _table_ready(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'for_rent_listings'"
    ).fetchone()
    return found is not None


def _has_column(conn: sqlite3.Connection) -> bool:
    return "walls_locked" in {str(row[1]) for row in conn.execute("PRAGMA table_info(rooms)")}


def _clean_ids(room_ids: Any) -> list[str]:
    if not isinstance(room_ids, list):
        raise ForRentError("for_rent_invalid")
    cleaned: list[str] = []
    for item in room_ids:
        room_id = str(item or "").strip()
        if room_id and room_id not in cleaned:
            cleaned.append(room_id)
    return cleaned


def _room_ids(value: str | None) -> list[str]:
    try:
        raw = json.loads(value or "[]")
    except json.JSONDecodeError:
        return []
    if not isinstance(raw, list):
        return []
    return _clean_ids(raw)
