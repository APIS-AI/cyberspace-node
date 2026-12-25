"""Store one live item wrap. The node runtime reaches this store through sprawl_live_records.

A wrap row is inserted only after check_wrap_transition accepts it.
already_wrapped follows an active external row for that item.
An unwrap is stored on that row only after check_unwrap_transition accepts it.
That check reads the row's phase, owner, and bridge.
This module does not copy those rules. The bridge is custodian, not owner.
A failed wrap does not delete the item and does not insert a row. A failed
unwrap leaves the open wrap in place. No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_unwrap import check_unwrap_transition
from sprawl_item_wrap import check_wrap_transition

class LiveItemWrapError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_wrap table and no other table."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_item_wrap (
            wrap_id TEXT PRIMARY KEY,
            item_id TEXT NOT NULL,
            owner_subject_id TEXT NOT NULL,
            bridge_subject_id TEXT NOT NULL,
            phase TEXT NOT NULL,
            custody_subject_id TEXT NOT NULL,
            lifecycle TEXT NOT NULL,
            ordinary_transfer_blocked INTEGER NOT NULL,
            external_active INTEGER NOT NULL,
            event TEXT NOT NULL,
            unwrap_id TEXT,
            unwrap_status TEXT,
            unwrap_custody_subject_id TEXT,
            unwrap_lifecycle TEXT,
            unwrap_transfer_blocked INTEGER,
            unwrap_external_active INTEGER,
            unwrap_native_active INTEGER,
            unwrap_event TEXT
        )
        """
    )


def store_wrap(
    conn: sqlite3.Connection,
    *,
    wrap_id: str,
    item_id: str,
    owner_subject_id: str,
    bridge_subject_id: str,
    from_phase: str,
    to_phase: str,
    custody_subject_id: str,
    lifecycle: str,
    ordinary_transfer_blocked: bool,
    external_active: bool,
    item_deleted: bool = False,
    writes_balance: bool = False,
    holds_sol: bool = False,
) -> dict[str, object]:
    """Insert the wrap row the check accepted. A refusal writes nothing."""
    accepted = check_wrap_transition(
        wrap_id=wrap_id,
        item_id=item_id,
        owner_subject_id=owner_subject_id,
        bridge_subject_id=bridge_subject_id,
        from_phase=from_phase,
        to_phase=to_phase,
        custody_subject_id=custody_subject_id,
        lifecycle=lifecycle,
        ordinary_transfer_blocked=ordinary_transfer_blocked,
        external_active=external_active,
        item_deleted=item_deleted,
        already_wrapped=_active_external(conn, item_id),
        writes_balance=writes_balance,
        holds_sol=holds_sol,
    )
    ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_item_wrap (
            wrap_id,
            item_id,
            owner_subject_id,
            bridge_subject_id,
            phase,
            custody_subject_id,
            lifecycle,
            ordinary_transfer_blocked,
            external_active,
            event
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            accepted["wrap_id"],
            accepted["item_id"],
            accepted["owner_subject_id"],
            accepted["bridge_subject_id"],
            accepted["to_phase"],
            accepted["custody_subject_id"],
            accepted["lifecycle"],
            int(accepted["ordinary_transfer_blocked"] is True),
            int(accepted["external_active"] is True),
            accepted["event"],
        ),
    )
    return accepted


def store_unwrap(
    conn: sqlite3.Connection,
    *,
    unwrap_id: str,
    item_id: str,
    owner_subject_id: str,
    bridge_subject_id: str,
    from_status: str,
    to_status: str,
    custody_subject_id: str,
    lifecycle: str,
    ordinary_transfer_blocked: bool,
    external_active: bool,
    native_active: bool,
    item_deleted: bool = False,
    writes_balance: bool = False,
    holds_sol: bool = False,
) -> dict[str, object]:
    """Store the unwrap on the open wrap. A later step updates that same row."""
    if type(item_id) is not str or item_id == "" or not _ready(conn):
        raise LiveItemWrapError("wrap_missing")
    matched = conn.execute(
        """
        SELECT wrap_id, phase, owner_subject_id, bridge_subject_id,
               unwrap_id, unwrap_status
        FROM live_item_wrap
        WHERE item_id = ? AND phase = 'wrap_completed' AND unwrap_id = ?
        """,
        (item_id, unwrap_id),
    ).fetchall()
    if len(matched) == 1:
        row = matched[0]
    elif len(matched) == 0:
        opened = conn.execute(
            """
            SELECT wrap_id, phase, owner_subject_id, bridge_subject_id,
                   unwrap_id, unwrap_status
            FROM live_item_wrap
            WHERE item_id = ? AND phase = 'wrap_completed' AND unwrap_id IS NULL
            """,
            (item_id,),
        ).fetchall()
        if len(opened) != 1:
            raise LiveItemWrapError("wrap_missing")
        row = opened[0]
    else:
        raise LiveItemWrapError("wrap_missing")
    (
        stored_wrap_id,
        stored_phase,
        stored_owner,
        stored_bridge,
        stored_unwrap_id,
        stored_unwrap_status,
    ) = row
    stored_from_status = "" if stored_unwrap_status is None else stored_unwrap_status
    if from_status != stored_from_status:
        raise LiveItemWrapError("status_mismatch")
    accepted = check_unwrap_transition(
        unwrap_id=unwrap_id,
        item_id=item_id,
        owner_subject_id=owner_subject_id,
        bridge_subject_id=bridge_subject_id,
        wrap_status=stored_phase,
        from_status=from_status,
        to_status=to_status,
        custody_subject_id=custody_subject_id,
        lifecycle=lifecycle,
        ordinary_transfer_blocked=ordinary_transfer_blocked,
        external_active=external_active,
        native_active=native_active,
        item_deleted=item_deleted,
        writes_balance=writes_balance,
        holds_sol=holds_sol,
    )
    if (
        accepted["owner_subject_id"] != stored_owner
        or accepted["bridge_subject_id"] != stored_bridge
    ):
        raise LiveItemWrapError("wrap_mismatch")
    ensure_schema(conn)
    updated = conn.execute(
        """
        UPDATE live_item_wrap
        SET unwrap_id = ?,
            unwrap_status = ?,
            unwrap_custody_subject_id = ?,
            unwrap_lifecycle = ?,
            unwrap_transfer_blocked = ?,
            unwrap_external_active = ?,
            unwrap_native_active = ?,
            unwrap_event = ?
        WHERE wrap_id = ?
          AND unwrap_id IS ?
          AND unwrap_status IS ?
        """,
        (
            accepted["unwrap_id"],
            accepted["status"],
            accepted["custody_subject_id"],
            accepted["lifecycle"],
            int(accepted["ordinary_transfer_blocked"] is True),
            int(accepted["external_active"] is True),
            int(accepted["native_active"] is True),
            accepted["event"],
            stored_wrap_id,
            stored_unwrap_id,
            stored_unwrap_status,
        ),
    )
    if updated.rowcount != 1:
        raise LiveItemWrapError("wrap_missing")
    return accepted


def _ready(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_item_wrap'
        """
    ).fetchone()
    return found is not None


def _active_external(conn: sqlite3.Connection, item_id: str) -> bool:
    """True when this item still has an active external wrap."""
    if type(item_id) is not str or item_id == "" or not _ready(conn):
        return False
    found = conn.execute(
        """
        SELECT 1 FROM live_item_wrap
        WHERE item_id = ?
          AND external_active = 1
          AND (unwrap_external_active IS NULL OR unwrap_external_active = 1)
        LIMIT 1
        """,
        (item_id,),
    ).fetchone()
    return found is not None


def _open_completed(conn: sqlite3.Connection, item_id: str) -> list[tuple]:
    """Open wrap_completed rows for this item."""
    if type(item_id) is not str or not _ready(conn):
        return []
    return conn.execute(
        """
        SELECT wrap_id, phase, owner_subject_id, bridge_subject_id
        FROM live_item_wrap
        WHERE item_id = ? AND unwrap_id IS NULL AND phase = 'wrap_completed'
        """,
        (item_id,),
    ).fetchall()
