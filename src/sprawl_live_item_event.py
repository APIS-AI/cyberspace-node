"""Append one live item event after check_item_event accepts it.

The node runtime reaches this store through sprawl_live_records.
An event is inserted only after the check accepts it.
This module does not copy those rules.
The table is append-only. A refusal does not append.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_item_event import ItemEventError, check_item_event

_TABLE = "live_item_event"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_item_event (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    actor_subject_id TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    prior_state_ref TEXT NOT NULL,
    item_id TEXT NOT NULL,
    definition_id TEXT NOT NULL
)
"""

_INSERT = """
INSERT INTO live_item_event (
    event_id, event_type, actor_subject_id, occurred_at,
    prior_state_ref, item_id, definition_id
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT event_id, event_type, actor_subject_id, occurred_at,
       prior_state_ref, item_id, definition_id
FROM live_item_event
WHERE event_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_item_event table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_item_event_no_update",
        """
        CREATE TRIGGER live_item_event_no_update
        BEFORE UPDATE ON live_item_event
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_item_event_no_delete",
        """
        CREATE TRIGGER live_item_event_no_delete
        BEFORE DELETE ON live_item_event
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


def _fetch(conn: sqlite3.Connection, event_id: str) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (event_id,)).fetchone()


def _same(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[0] == accepted["event_id"]
        and row[1] == accepted["event_type"]
        and row[2] == accepted["actor_subject_id"]
        and row[3] == accepted["occurred_at"]
        and row[4] == accepted["prior_state_ref"]
        and row[5] == accepted["item_id"]
        and row[6] == accepted["definition_id"]
    )


def append_item_event(
    conn: sqlite3.Connection,
    *,
    event_id: str,
    event_type: str,
    actor_subject_id: str,
    occurred_at: str,
    prior_state_ref: str,
    item_id: str = "",
    definition_id: str = "",
    rewrites_history: bool = False,
) -> dict[str, object]:
    """Append one event. The same event does not write again."""
    accepted = check_item_event(
        event_id=event_id,
        event_type=event_type,
        actor_subject_id=actor_subject_id,
        occurred_at=occurred_at,
        prior_state_ref=prior_state_ref,
        item_id=item_id,
        definition_id=definition_id,
        rewrites_history=rewrites_history,
    )
    stored_id = accepted["event_id"]
    if type(stored_id) is not str:
        raise ItemEventError("id_missing")
    stored = _fetch(conn, stored_id)
    if stored is not None:
        if _same(stored, accepted):
            return accepted
        raise ItemEventError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            accepted["event_id"],
            accepted["event_type"],
            accepted["actor_subject_id"],
            accepted["occurred_at"],
            accepted["prior_state_ref"],
            accepted["item_id"],
            accepted["definition_id"],
        ),
    )
    return accepted
