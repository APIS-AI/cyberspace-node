"""Live attachment rows. The node runtime reaches this store through sprawl_live_records.

An attachment is not ownership and not a control grant.
Depth stays at one. This module does not copy attachment rules.
check_attachment and check_detach decide. A refused check writes nothing.
No lamport, balance, or fee column.
"""

from __future__ import annotations

import sqlite3

from sprawl_attachment import check_attachment, check_detach


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create only the live_attachment table."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_attachment (
            attachment_id TEXT PRIMARY KEY,
            parent_asset_ref TEXT NOT NULL,
            parent_class TEXT NOT NULL,
            attached_good_id TEXT NOT NULL,
            attach_point TEXT NOT NULL,
            attached_at TEXT NOT NULL,
            local_position TEXT NOT NULL,
            local_rotation TEXT NOT NULL,
            local_scale TEXT NOT NULL,
            attachment_state TEXT NOT NULL,
            depth INTEGER NOT NULL
        )
        """
    )


def attach(
    conn: sqlite3.Connection,
    *,
    attachment_id: str,
    parent_asset_ref: str,
    parent_class: str,
    attached_good_id: str,
    attach_point: str,
    attached_at: str,
    local_position: str,
    local_rotation: str,
    local_scale: str,
    attachment_state: str,
) -> dict[str, object]:
    """Store one row after check_attachment accepts it."""
    seen = check_attachment(
        attachment_id=attachment_id,
        parent_asset_ref=parent_asset_ref,
        parent_class=parent_class,
        attached_good_id=attached_good_id,
        attach_point=attach_point,
        attached_at=attached_at,
        local_position=local_position,
        local_rotation=local_rotation,
        local_scale=local_scale,
        attachment_state=attachment_state,
        depth=1,
        parent_is_attached_good=_parent_is_attached_good(conn, parent_asset_ref),
        good_destroyed=False,
        holds_sol=False,
        writes_balance=False,
    )
    ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_attachment (
            attachment_id,
            parent_asset_ref,
            parent_class,
            attached_good_id,
            attach_point,
            attached_at,
            local_position,
            local_rotation,
            local_scale,
            attachment_state,
            depth
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            seen["attachment_id"],
            seen["parent_asset_ref"],
            seen["parent_class"],
            seen["attached_good_id"],
            seen["attach_point"],
            seen["attached_at"],
            seen["local_position"],
            seen["local_rotation"],
            seen["local_scale"],
            seen["attachment_state"],
            seen["depth"],
        ),
    )
    stored = dict(seen)
    stored["stored"] = True
    return stored


def detach(
    conn: sqlite3.Connection,
    *,
    attachment_id: str,
    binding_class: str,
) -> dict[str, object]:
    """A keep binding removes the row. consumed_on_detach keeps that row."""
    seen = check_detach(
        attachment_id=attachment_id,
        binding_class=binding_class,
        child_active=_child_active(conn, attachment_id),
        holds_sol=False,
        writes_balance=False,
    )
    kept = False
    if _table_ready(conn):
        if seen["attachment_state"] == "consumed":
            conn.execute(
                """
                UPDATE live_attachment
                SET attachment_state = ?
                WHERE attachment_id = ?
                """,
                (seen["attachment_state"], seen["attachment_id"]),
            )
            found = conn.execute(
                "SELECT 1 FROM live_attachment WHERE attachment_id = ?",
                (seen["attachment_id"],),
            ).fetchone()
            kept = found is not None
        else:
            conn.execute(
                "DELETE FROM live_attachment WHERE attachment_id = ?",
                (seen["attachment_id"],),
            )
    stored = dict(seen)
    stored["stored"] = kept
    return stored


def _table_ready(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'live_attachment'"
    ).fetchone()
    return found is not None


def _parent_is_attached_good(conn: sqlite3.Connection, parent_asset_ref: str) -> bool:
    if not _table_ready(conn):
        return False
    row = conn.execute(
        "SELECT 1 FROM live_attachment WHERE attached_good_id = ? LIMIT 1",
        (parent_asset_ref,),
    ).fetchone()
    return row is not None


def _child_active(conn: sqlite3.Connection, attachment_id: str) -> bool:
    if not _table_ready(conn):
        return False
    row = conn.execute(
        "SELECT attached_good_id FROM live_attachment WHERE attachment_id = ?",
        (attachment_id,),
    ).fetchone()
    if row is None:
        return False
    child = conn.execute(
        "SELECT 1 FROM live_attachment WHERE parent_asset_ref = ? LIMIT 1",
        (row[0],),
    ).fetchone()
    return child is not None
