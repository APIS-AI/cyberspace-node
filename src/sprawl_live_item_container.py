"""Store one live_item_container row after a container check accepts it.

This module writes the accepted place, remove, and release rows. It does
not open an HTTP route, check a login, call Solana, or hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_container import (
    ItemContainerError,
    check_container_destroyed,
    check_container_moved,
    check_container_place,
    check_container_remove,
)

_TABLE = "live_item_container"


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_item_container (
            item_id TEXT NOT NULL PRIMARY KEY,
            container_id TEXT NOT NULL,
            content_owner_id TEXT NOT NULL,
            container_owner_id TEXT NOT NULL,
            location_type TEXT NOT NULL,
            location_ref TEXT NOT NULL,
            record_state TEXT NOT NULL
        )
        """
    )


def _table_exists(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (_TABLE,),
    ).fetchone()
    return found is not None


def _read_item(conn: sqlite3.Connection, item_id: str) -> tuple | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        """
        SELECT item_id, container_id, content_owner_id, container_owner_id,
               location_type, location_ref, record_state
        FROM live_item_container
        WHERE item_id = ?
        """,
        (item_id,),
    ).fetchone()


def place_content(
    conn: sqlite3.Connection,
    *,
    item_id: str,
    container_id: str,
    content_owner_id: str,
    container_owner_id: str,
    definition_type: str,
    held_count: int,
    capacity: int | None,
    allowed_types: list[str] | None,
    item_definition_type: str,
    is_locked: bool,
    ancestor_ids: list[str],
    max_nesting_depth: int,
) -> dict[str, object]:
    stored = _read_item(conn, item_id)
    if stored is None:
        accepted = check_container_place(
            item_id=item_id,
            container_id=container_id,
            content_owner_id=content_owner_id,
            container_owner_id=container_owner_id,
            definition_type=definition_type,
            held_count=held_count,
            capacity=capacity,
            allowed_types=allowed_types,
            item_definition_type=item_definition_type,
            is_locked=is_locked,
            ancestor_ids=ancestor_ids,
            max_nesting_depth=max_nesting_depth,
        )
        ensure_schema(conn)
        conn.execute(
            """
            INSERT INTO live_item_container (
                item_id, container_id, content_owner_id, container_owner_id,
                location_type, location_ref, record_state
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                accepted["item_id"],
                accepted["container_id"],
                accepted["content_owner_id"],
                accepted["container_owner_id"],
                accepted["location_type"],
                accepted["location_ref"],
                "placed",
            ),
        )
        return accepted

    stored_owner = stored[2]
    stored_state = stored[6]
    if content_owner_id != stored_owner:
        raise ItemContainerError("owner_mismatch")
    if stored_state == "placed":
        raise ItemContainerError("status_mismatch")

    accepted = check_container_place(
        item_id=item_id,
        container_id=container_id,
        content_owner_id=content_owner_id,
        container_owner_id=container_owner_id,
        definition_type=definition_type,
        held_count=held_count,
        capacity=capacity,
        allowed_types=allowed_types,
        item_definition_type=item_definition_type,
        is_locked=is_locked,
        ancestor_ids=ancestor_ids,
        max_nesting_depth=max_nesting_depth,
    )
    cursor = conn.execute(
        """
        UPDATE live_item_container
        SET container_id = ?,
            container_owner_id = ?,
            location_type = ?,
            location_ref = ?,
            record_state = ?
        WHERE item_id = ?
          AND content_owner_id = ?
          AND record_state = ?
        """,
        (
            accepted["container_id"],
            accepted["container_owner_id"],
            accepted["location_type"],
            accepted["location_ref"],
            "placed",
            stored[0],
            stored_owner,
            stored_state,
        ),
    )
    if cursor.rowcount != 1:
        raise ItemContainerError("container_missing")
    return accepted


def remove_content(
    conn: sqlite3.Connection,
    *,
    item_id: str,
    container_id: str,
    content_owner_id: str,
    owner_changed: bool,
) -> dict[str, object]:
    stored = _read_item(conn, item_id)
    if stored is None:
        raise ItemContainerError("container_missing")

    stored_container = stored[1]
    stored_owner = stored[2]
    stored_state = stored[6]
    if content_owner_id != stored_owner:
        raise ItemContainerError("owner_mismatch")
    if container_id != stored_container:
        raise ItemContainerError("container_mismatch")
    if stored_state != "placed":
        raise ItemContainerError("status_mismatch")

    accepted = check_container_remove(
        item_id=item_id,
        container_id=container_id,
        content_owner_id=content_owner_id,
        owner_changed=owner_changed,
    )
    cursor = conn.execute(
        """
        UPDATE live_item_container
        SET record_state = ?
        WHERE item_id = ?
          AND content_owner_id = ?
          AND container_id = ?
          AND record_state = ?
        """,
        ("removed", stored[0], stored_owner, stored_container, stored_state),
    )
    if cursor.rowcount != 1:
        raise ItemContainerError("container_missing")
    return accepted


def note_container_moved(
    conn: sqlite3.Connection,
    *,
    container_id: str,
    rewrite_contents: bool,
) -> dict[str, object]:
    return check_container_moved(
        container_id=container_id,
        rewrite_contents=rewrite_contents,
    )


def release_container_contents(
    conn: sqlite3.Connection,
    *,
    container_id: str,
    destroy_contents: bool,
    next_location: str,
) -> dict[str, object]:
    accepted = check_container_destroyed(
        container_id=container_id,
        destroy_contents=destroy_contents,
        next_location=next_location,
    )
    if not _table_exists(conn):
        raise ItemContainerError("status_mismatch")
    placed = conn.execute(
        """
        SELECT item_id
        FROM live_item_container
        WHERE container_id = ? AND record_state = ?
        """,
        (container_id, "placed"),
    ).fetchall()
    if len(placed) == 0:
        raise ItemContainerError("status_mismatch")
    location = accepted["contents_location"]
    cursor = conn.execute(
        """
        UPDATE live_item_container
        SET location_type = ?,
            location_ref = ?,
            record_state = ?
        WHERE container_id = ?
          AND record_state = ?
        """,
        (location, location, "released", container_id, "placed"),
    )
    if cursor.rowcount != len(placed):
        raise ItemContainerError("container_missing")
    return accepted
