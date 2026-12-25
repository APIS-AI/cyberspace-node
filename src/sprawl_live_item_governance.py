"""Store one live item governance row after a governance check accepts it.

The node runtime reaches this store through sprawl_live_records.
A suspend, quarantine, clear, or destroy is written only after its check
accepts it. This module does not copy those rules.
A quarantine, a clear, and a destroy keep the item record.
A refused check writes nothing. No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_governance import (
    ItemGovernanceError,
    check_item_clear,
    check_item_destroy,
    check_item_quarantine,
    check_item_suspend,
)

_TABLE = "live_item_governance"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_item_governance (
    item_id TEXT PRIMARY KEY,
    actor_role TEXT NOT NULL,
    lifecycle TEXT NOT NULL,
    prior_lifecycle TEXT NOT NULL,
    reason TEXT NOT NULL,
    authority_ref TEXT NOT NULL,
    imposer_role TEXT NOT NULL,
    record_state TEXT NOT NULL
)
"""

_INSERT = """
INSERT INTO live_item_governance (
    item_id, actor_role, lifecycle, prior_lifecycle, reason,
    authority_ref, imposer_role, record_state
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT item_id, actor_role, lifecycle, prior_lifecycle, reason,
       authority_ref, imposer_role, record_state
FROM live_item_governance
WHERE item_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_governance table and no other table."""
    conn.execute(_CREATE)


def _table_exists(conn: sqlite3.Connection) -> bool:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (_TABLE,),
    ).fetchone()
    return found is not None


def _fetch(conn: sqlite3.Connection, item_id: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (item_id,)).fetchone()


def _stored(conn: sqlite3.Connection, item_id: object) -> tuple[object, ...] | None:
    if type(item_id) is not str:
        return None
    return _fetch(conn, item_id)


def _save(conn: sqlite3.Connection, row: tuple[object, ...], **changes: object) -> None:
    current = {
        "actor_role": row[1],
        "lifecycle": row[2],
        "prior_lifecycle": row[3],
        "reason": row[4],
        "authority_ref": row[5],
        "imposer_role": row[6],
        "record_state": row[7],
    }
    current.update(changes)
    same = (
        current["actor_role"] == row[1]
        and current["lifecycle"] == row[2]
        and current["prior_lifecycle"] == row[3]
        and current["reason"] == row[4]
        and current["authority_ref"] == row[5]
        and current["imposer_role"] == row[6]
        and current["record_state"] == row[7]
    )
    if same:
        return
    cursor = conn.execute(
        """
        UPDATE live_item_governance
        SET actor_role = ?,
            lifecycle = ?,
            prior_lifecycle = ?,
            reason = ?,
            authority_ref = ?,
            imposer_role = ?,
            record_state = ?
        WHERE item_id = ?
          AND lifecycle = ?
          AND record_state = ?
        """,
        (
            current["actor_role"],
            current["lifecycle"],
            current["prior_lifecycle"],
            current["reason"],
            current["authority_ref"],
            current["imposer_role"],
            current["record_state"],
            row[0],
            row[2],
            row[7],
        ),
    )
    if cursor.rowcount != 1:
        raise ItemGovernanceError("record_missing")


def _prior(accepted: dict[str, object]) -> str:
    lifecycle = accepted["lifecycle"]
    if type(lifecycle) is not str or lifecycle == "":
        raise ItemGovernanceError("bad_lifecycle")
    return lifecycle


def _insert(
    conn: sqlite3.Connection,
    *,
    item_id: object,
    actor_role: object,
    lifecycle: object,
    prior_lifecycle: object,
    reason: object,
    authority_ref: object,
    imposer_role: object,
    record_state: object,
) -> None:
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            item_id,
            actor_role,
            lifecycle,
            prior_lifecycle,
            reason,
            authority_ref,
            imposer_role,
            record_state,
        ),
    )


def store_suspend(
    conn: sqlite3.Connection,
    *,
    item_id: str,
    actor_role: str,
    action: str,
) -> dict[str, object]:
    """Store an allowed action on a suspended item. A refusal writes nothing."""
    stored = _stored(conn, item_id)
    if stored is not None and stored[2] not in ("active", "suspended"):
        raise ItemGovernanceError("status_mismatch")
    accepted = check_item_suspend(
        item_id=item_id,
        actor_role=actor_role,
        action=action,
    )
    if stored is None:
        _insert(
            conn,
            item_id=accepted["item_id"],
            actor_role=accepted["actor_role"],
            lifecycle="suspended",
            prior_lifecycle="",
            reason="",
            authority_ref="",
            imposer_role=accepted["actor_role"],
            record_state="open",
        )
        return accepted
    if stored[2] == "suspended":
        _save(conn, stored, actor_role=accepted["actor_role"])
        return accepted
    _save(
        conn,
        stored,
        actor_role=accepted["actor_role"],
        lifecycle="suspended",
        reason="",
        authority_ref="",
        imposer_role=accepted["actor_role"],
        record_state="open",
    )
    return accepted


def store_quarantine(
    conn: sqlite3.Connection,
    *,
    item_id: str,
    actor_role: str,
    reason: str,
    authority_ref: str,
) -> dict[str, object]:
    """Store one quarantine. A second quarantine writes nothing."""
    stored = _stored(conn, item_id)
    if stored is not None and stored[2] not in ("active", "suspended"):
        raise ItemGovernanceError("status_mismatch")
    accepted = check_item_quarantine(
        item_id=item_id,
        actor_role=actor_role,
        reason=reason,
        authority_ref=authority_ref,
    )
    if stored is None:
        _insert(
            conn,
            item_id=accepted["item_id"],
            actor_role=accepted["actor_role"],
            lifecycle="quarantined",
            prior_lifecycle="",
            reason=accepted["reason"],
            authority_ref=accepted["authority_ref"],
            imposer_role=accepted["actor_role"],
            record_state="open",
        )
        return accepted
    _save(
        conn,
        stored,
        actor_role=accepted["actor_role"],
        lifecycle="quarantined",
        reason=accepted["reason"],
        authority_ref=accepted["authority_ref"],
        imposer_role=accepted["actor_role"],
        record_state="open",
    )
    return accepted


def store_clear(
    conn: sqlite3.Connection,
    *,
    item_id: str,
    from_lifecycle: str,
    to_lifecycle: str,
    imposer_role: str,
    actor_role: str,
    dispute_resolved: bool,
) -> dict[str, object]:
    """Update one clear. A missing row does not create the table."""
    stored = _stored(conn, item_id)
    if stored is None:
        raise ItemGovernanceError("record_missing")
    if stored[2] == "destroyed" or stored[7] == "destroyed":
        raise ItemGovernanceError("status_mismatch")
    if stored[2] != from_lifecycle:
        raise ItemGovernanceError("status_mismatch")
    if stored[6] != imposer_role:
        raise ItemGovernanceError("imposer_mismatch")
    accepted = check_item_clear(
        item_id=item_id,
        from_lifecycle=from_lifecycle,
        to_lifecycle=to_lifecycle,
        imposer_role=imposer_role,
        actor_role=actor_role,
        dispute_resolved=dispute_resolved,
    )
    if accepted["to_lifecycle"] == "destroyed":
        _save(
            conn,
            stored,
            actor_role=accepted["actor_role"],
            lifecycle="destroyed",
            prior_lifecycle=accepted["from_lifecycle"],
            record_state="destroyed",
        )
        return accepted
    _save(
        conn,
        stored,
        actor_role=accepted["actor_role"],
        lifecycle=accepted["to_lifecycle"],
        record_state="open",
    )
    return accepted


def store_destroy(
    conn: sqlite3.Connection,
    *,
    item_id: str,
    actor_role: str,
    reason: str,
    lifecycle: str,
) -> dict[str, object]:
    """Store one destruction. The row stays readable."""
    stored = _stored(conn, item_id)
    if stored is not None and (stored[2] == "destroyed" or stored[7] == "destroyed"):
        raise ItemGovernanceError("status_mismatch")
    if stored is not None and stored[2] != lifecycle:
        raise ItemGovernanceError("lifecycle_mismatch")
    accepted = check_item_destroy(
        item_id=item_id,
        actor_role=actor_role,
        reason=reason,
        lifecycle=lifecycle,
    )
    prior = _prior(accepted)
    if stored is None:
        _insert(
            conn,
            item_id=accepted["item_id"],
            actor_role=accepted["actor_role"],
            lifecycle="destroyed",
            prior_lifecycle=prior,
            reason=accepted["reason"],
            authority_ref="",
            imposer_role="",
            record_state="destroyed",
        )
        return accepted
    _save(
        conn,
        stored,
        actor_role=accepted["actor_role"],
        lifecycle="destroyed",
        prior_lifecycle=prior,
        reason=accepted["reason"],
        record_state="destroyed",
    )
    return accepted
