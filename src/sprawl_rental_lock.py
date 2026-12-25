"""Stock refusal of a rented room or wall edit.

The node does not create ``parcel_rentals`` and does not write a rental. A
publisher leaves the row. A missing table is not a rental. A row that names
no rooms is not a rental: this node has no parcel geometry, and an empty list
is not a parcel. A row that names rooms covers those rooms. A row that names
a contract counts only when one stored rent-open signature matches, and a
stored release for that contract does not count. A row that names no contract
is still the publication. A create that names another parcel is not that
rental. The lock lifts at ``rental_end_at``.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any

import sprawl_rental_count as rental_count


_HELD = frozenset({"", "active", "rented"})
_RELEASED = frozenset({"ended", "cancelled", "canceled", "evicted", "expired", "inactive"})


def mutation_blocked(
    conn: sqlite3.Connection,
    *,
    action: str,
    room_id: str = "",
    parcel_id: str = "",
    now: datetime | None = None,
) -> bool:
    locks = active_locks(conn, now)
    if not locks:
        return False
    if action == "room.create":
        named = str(parcel_id or "").strip()
        if not named:
            return True
        return any(named == lock["parcel_id"] for lock in locks)
    room_key = str(room_id or "").strip()
    return any(room_key and room_key in lock["room_ids"] for lock in locks)


def active_locks(
    conn: sqlite3.Connection,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    if not _table_ready(conn):
        return []
    columns = _columns(conn)
    if "rental_end_at" not in columns:
        return []
    moment = now or datetime.now(UTC)
    parcel_sql = "parcel_id" if "parcel_id" in columns else "'' AS parcel_id"
    rooms_sql = "room_ids_json" if "room_ids_json" in columns else "'[]' AS room_ids_json"
    status_sql = "rental_status" if "rental_status" in columns else "'' AS rental_status"
    evicted_sql = "evicted_at" if "evicted_at" in columns else "'' AS evicted_at"
    count_sql = rental_count.sql_columns(columns)
    rows = conn.execute(
        f"""
        SELECT {parcel_sql}, {rooms_sql}, rental_end_at, {status_sql}, {evicted_sql}, {count_sql}
        FROM parcel_rentals
        """
    ).fetchall()
    locks: list[dict[str, Any]] = []
    for row in rows:
        if not _held(row, moment):
            continue
        if rental_count.phase(conn, row) not in ("legacy", "open"):
            continue
        room_ids = _room_ids(row["room_ids_json"])
        if not room_ids:
            continue
        locks.append(
            {
                "parcel_id": str(row["parcel_id"] or "").strip(),
                "room_ids": room_ids,
                "rental_end_at": str(row["rental_end_at"] or "").strip(),
            }
        )
    return locks


def cover_note(locks: list[dict[str, Any]], room_id: str) -> dict[str, str] | None:
    room_key = str(room_id or "").strip()
    chosen: dict[str, Any] | None = None
    for lock in locks:
        if room_key not in lock["room_ids"]:
            continue
        if chosen is None or str(lock["rental_end_at"]) > str(chosen["rental_end_at"]):
            chosen = lock
    if chosen is None:
        return None
    return {
        "rental_status": "active",
        "rental_end_at": str(chosen["rental_end_at"]),
        "parcel_id": str(chosen["parcel_id"]),
    }


def _held(row: sqlite3.Row, now: datetime) -> bool:
    if str(row["evicted_at"] or "").strip():
        return False
    status = str(row["rental_status"] or "").strip().lower()
    if status in _RELEASED:
        return False
    if status not in _HELD:
        return True
    end = _timestamp(str(row["rental_end_at"] or ""))
    if end is None:
        return True
    return end > now


def _room_ids(value: str | None) -> set[str]:
    try:
        raw = json.loads(value or "[]")
    except json.JSONDecodeError:
        return set()
    if not isinstance(raw, list):
        return set()
    return {str(item).strip() for item in raw if str(item).strip()}


def _timestamp(value: str) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def _table_ready(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'parcel_rentals'"
    ).fetchone()
    return found is not None


def _columns(conn: sqlite3.Connection) -> set[str]:
    return {str(row[1]) for row in conn.execute("PRAGMA table_info(parcel_rentals)")}


def tenants_to_return(
    conn: sqlite3.Connection,
    *,
    remembered: list[dict[str, Any]],
    now: datetime | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Renters who no longer hold the rooms they had, and the holds that remain.

    A published row that is no longer held still names its renter. A remembered
    hold whose row is gone is the same release. This does not write
    ``parcel_rentals`` and does not move objects.
    """
    conn.row_factory = sqlite3.Row
    moment = now or datetime.now(UTC)
    active: dict[tuple[str, str], set[str]] = {}
    ended: list[tuple[str, str, set[str]]] = []
    if _table_ready(conn):
        columns = _columns(conn)
        if "rental_end_at" in columns:
            renter_sql = _renter_sql(columns)
            parcel_sql = "parcel_id" if "parcel_id" in columns else "'' AS parcel_id"
            rooms_sql = "room_ids_json" if "room_ids_json" in columns else "'[]' AS room_ids_json"
            status_sql = "rental_status" if "rental_status" in columns else "'' AS rental_status"
            evicted_sql = "evicted_at" if "evicted_at" in columns else "'' AS evicted_at"
            count_sql = rental_count.sql_columns(columns)
            rows = conn.execute(
                f"""
                SELECT {parcel_sql}, {rooms_sql}, rental_end_at, {status_sql}, {evicted_sql}, {renter_sql}, {count_sql}
                FROM parcel_rentals
                """
            ).fetchall()
            for row in rows:
                renter = str(row["renter_identity_id"] or "").strip()
                rooms = _room_ids(row["room_ids_json"])
                parcel_id = str(row["parcel_id"] or "").strip()
                if not renter or not rooms or not parcel_id:
                    continue
                counted = rental_count.phase(conn, row)
                if _held(row, moment) and counted in ("legacy", "open"):
                    active.setdefault((parcel_id, renter), set()).update(rooms)
                elif counted == "waiting":
                    continue
                else:
                    ended.append((parcel_id, renter, rooms))
    pending: dict[tuple[str, str], set[str]] = {}

    def _add(parcel_id: str, renter: str, rooms: set[str]) -> None:
        if not parcel_id or not renter or not rooms:
            return
        pending.setdefault((parcel_id, renter), set()).update(rooms)

    for item in remembered:
        parcel_id = str(item.get("parcel_id") or "").strip()
        renter = str(item.get("renter_identity_id") or "").strip()
        rooms = _room_set(item.get("room_ids"))
        current = active.get((parcel_id, renter))
        if current is None:
            _add(parcel_id, renter, rooms)
        else:
            _add(parcel_id, renter, rooms - current)
    for parcel_id, renter, rooms in ended:
        if (parcel_id, renter) in active:
            continue
        _add(parcel_id, renter, rooms)
    return _hold_list(pending), _hold_list(active)


def _renter_sql(columns: set[str]) -> str:
    if "renter_identity_id" in columns:
        return "renter_identity_id"
    if "tenant_id" in columns:
        return "tenant_id AS renter_identity_id"
    return "'' AS renter_identity_id"


def _room_set(value: Any) -> set[str]:
    if isinstance(value, str):
        return _room_ids(value)
    if isinstance(value, (list, set, tuple)):
        return {str(item).strip() for item in value if str(item).strip()}
    return set()


def _hold_list(holds: dict[tuple[str, str], set[str]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for (parcel_id, renter), rooms in sorted(holds.items()):
        if not rooms:
            continue
        items.append(
            {
                "parcel_id": parcel_id,
                "renter_identity_id": renter,
                "room_ids": sorted(rooms),
            }
        )
    return items
