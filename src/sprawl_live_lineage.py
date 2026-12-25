"""Append-only live lineage store. The node runtime reaches this store through sprawl_live_records.

An event is inserted only after check_provenance_event accepts it.
An edge is inserted only after check_lineage_edge accepts it.
This module does not copy those rules. Lineage does not route SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_lineage_edge import check_lineage_edge
from sprawl_provenance_event import check_provenance_event


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create only live_provenance_event and live_lineage_edge."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_provenance_event (
            provenance_event_id TEXT PRIMARY KEY,
            asset_class TEXT NOT NULL,
            asset_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            actor_subject_id TEXT NOT NULL,
            occurred_at TEXT NOT NULL,
            related_record_ref TEXT NOT NULL,
            lineage_kind TEXT NOT NULL,
            destroyed INTEGER NOT NULL,
            history_kept INTEGER NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS live_lineage_edge (
            lineage_edge_id TEXT PRIMARY KEY,
            child_asset_id TEXT NOT NULL,
            parent_asset_id TEXT NOT NULL,
            edge_type TEXT NOT NULL,
            created_by_event_id TEXT NOT NULL,
            edge_state TEXT NOT NULL,
            edge_kind TEXT NOT NULL,
            visible INTEGER NOT NULL
        )
        """
    )
    _ensure_trigger(
        conn,
        "live_provenance_event_no_update",
        """
        CREATE TRIGGER live_provenance_event_no_update
        BEFORE UPDATE ON live_provenance_event
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_provenance_event_no_delete",
        """
        CREATE TRIGGER live_provenance_event_no_delete
        BEFORE DELETE ON live_provenance_event
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_lineage_edge_no_update",
        """
        CREATE TRIGGER live_lineage_edge_no_update
        BEFORE UPDATE ON live_lineage_edge
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_lineage_edge_no_delete",
        """
        CREATE TRIGGER live_lineage_edge_no_delete
        BEFORE DELETE ON live_lineage_edge
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )


def append_provenance_event(
    conn: sqlite3.Connection,
    *,
    provenance_event_id: str,
    asset_class: str,
    asset_id: str,
    event_type: str,
    actor_subject_id: str,
    occurred_at: str,
    related_record_ref: str,
    computes_split: bool = False,
    rewrites_history: bool = False,
    destroyed: bool = False,
    history_kept: bool = True,
) -> dict[str, object]:
    """Insert one event after check_provenance_event accepts it."""
    accepted = check_provenance_event(
        provenance_event_id=provenance_event_id,
        asset_class=asset_class,
        asset_id=asset_id,
        event_type=event_type,
        actor_subject_id=actor_subject_id,
        occurred_at=occurred_at,
        related_record_ref=related_record_ref,
        computes_split=computes_split,
        rewrites_history=rewrites_history,
        destroyed=destroyed,
        history_kept=history_kept,
    )
    row = {
        "provenance_event_id": accepted["provenance_event_id"],
        "asset_class": accepted["asset_class"],
        "asset_id": accepted["asset_id"],
        "event_type": accepted["event_type"],
        "actor_subject_id": accepted["actor_subject_id"],
        "occurred_at": accepted["occurred_at"],
        "related_record_ref": accepted["related_record_ref"],
        "lineage_kind": accepted["lineage_kind"],
        "destroyed": accepted["destroyed"],
        "history_kept": accepted["history_kept"],
    }
    _insert(
        conn,
        """
        INSERT INTO live_provenance_event (
            provenance_event_id,
            asset_class,
            asset_id,
            event_type,
            actor_subject_id,
            occurred_at,
            related_record_ref,
            lineage_kind,
            destroyed,
            history_kept
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            row["provenance_event_id"],
            row["asset_class"],
            row["asset_id"],
            row["event_type"],
            row["actor_subject_id"],
            row["occurred_at"],
            row["related_record_ref"],
            row["lineage_kind"],
            int(row["destroyed"] is True),
            int(row["history_kept"] is True),
        ),
    )
    return row


def append_lineage_edge(
    conn: sqlite3.Connection,
    *,
    lineage_edge_id: str,
    child_asset_id: str,
    parent_asset_id: str,
    edge_type: str,
    created_by_event_id: str,
    edge_state: str,
    computes_split: bool = False,
    rewrites_history: bool = False,
) -> dict[str, object]:
    """Insert one edge after check_lineage_edge accepts it.

    The parent exists only when a provenance event already names that asset.
    """
    accepted = check_lineage_edge(
        lineage_edge_id=lineage_edge_id,
        child_asset_id=child_asset_id,
        parent_asset_id=parent_asset_id,
        edge_type=edge_type,
        created_by_event_id=created_by_event_id,
        edge_state=edge_state,
        parent_exists=_parent_recorded(conn, parent_asset_id),
        computes_split=computes_split,
        rewrites_history=rewrites_history,
    )
    row = {
        "lineage_edge_id": accepted["lineage_edge_id"],
        "child_asset_id": accepted["child_asset_id"],
        "parent_asset_id": accepted["parent_asset_id"],
        "edge_type": accepted["edge_type"],
        "created_by_event_id": accepted["created_by_event_id"],
        "edge_state": accepted["edge_state"],
        "edge_kind": accepted["edge_kind"],
        "visible": accepted["visible"],
    }
    _insert(
        conn,
        """
        INSERT INTO live_lineage_edge (
            lineage_edge_id,
            child_asset_id,
            parent_asset_id,
            edge_type,
            created_by_event_id,
            edge_state,
            edge_kind,
            visible
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            row["lineage_edge_id"],
            row["child_asset_id"],
            row["parent_asset_id"],
            row["edge_type"],
            row["created_by_event_id"],
            row["edge_state"],
            row["edge_kind"],
            int(row["visible"] is True),
        ),
    )
    return row


def query_asset(conn: sqlite3.Connection, asset_id: str) -> dict[str, object]:
    """Return events and edges that name this asset. Does not route SOL."""
    events = [
        {
            "provenance_event_id": row[0],
            "asset_class": row[1],
            "asset_id": row[2],
            "event_type": row[3],
            "actor_subject_id": row[4],
            "occurred_at": row[5],
            "related_record_ref": row[6],
            "lineage_kind": row[7],
            "destroyed": bool(row[8]),
            "history_kept": bool(row[9]),
        }
        for row in conn.execute(
            """
            SELECT provenance_event_id, asset_class, asset_id, event_type,
                   actor_subject_id, occurred_at, related_record_ref,
                   lineage_kind, destroyed, history_kept
            FROM live_provenance_event
            WHERE asset_id = ?
            ORDER BY rowid
            """,
            (asset_id,),
        )
    ]
    edges = [
        {
            "lineage_edge_id": row[0],
            "child_asset_id": row[1],
            "parent_asset_id": row[2],
            "edge_type": row[3],
            "created_by_event_id": row[4],
            "edge_state": row[5],
            "edge_kind": row[6],
            "visible": bool(row[7]),
        }
        for row in conn.execute(
            """
            SELECT lineage_edge_id, child_asset_id, parent_asset_id, edge_type,
                   created_by_event_id, edge_state, edge_kind, visible
            FROM live_lineage_edge
            WHERE child_asset_id = ? OR parent_asset_id = ?
            ORDER BY rowid
            """,
            (asset_id, asset_id),
        )
    ]
    return {
        "asset_id": asset_id,
        "events": events,
        "edges": edges,
        "routes_sol": False,
    }


def _parent_recorded(conn: sqlite3.Connection, asset_id: str) -> bool:
    """True when a provenance event already names this asset."""
    if type(asset_id) is not str or asset_id == "":
        return False
    ready = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_provenance_event'
        """
    ).fetchone()
    if ready is None:
        return False
    found = conn.execute(
        "SELECT 1 FROM live_provenance_event WHERE asset_id = ? LIMIT 1",
        (asset_id,),
    ).fetchone()
    return found is not None


def _ensure_trigger(conn: sqlite3.Connection, name: str, sql: str) -> None:
    found = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'trigger' AND name = ?",
        (name,),
    ).fetchone()
    if found is None:
        conn.execute(sql)


def _insert(conn: sqlite3.Connection, sql: str, params: tuple[object, ...]) -> None:
    started_here = not conn.in_transaction
    try:
        conn.execute(sql, params)
    except Exception:
        if started_here and conn.in_transaction:
            conn.rollback()
        raise
    if started_here and conn.in_transaction:
        conn.commit()
