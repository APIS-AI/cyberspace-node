"""Store one live provenance root after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A root is written only after check_provenance_root accepts it.
This module does not copy those rules.
One asset has one root. A second root is refused.
A destroyed asset stays readable. The table is append-only.
Lineage does not route SOL.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_provenance_root import ProvenanceRootError, check_provenance_root

_TABLE = "live_provenance_root"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_provenance_root (
    asset_class TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    root_event_id TEXT NOT NULL,
    root_type TEXT NOT NULL,
    destroyed INTEGER NOT NULL,
    root_kept INTEGER NOT NULL,
    PRIMARY KEY (asset_class, asset_id)
)
"""

_INSERT = """
INSERT INTO live_provenance_root (
    asset_class, asset_id, root_event_id, root_type, destroyed, root_kept
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT asset_class, asset_id, root_event_id, root_type, destroyed, root_kept
FROM live_provenance_root
WHERE asset_class = ? AND asset_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_provenance_root table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_provenance_root_no_update",
        """
        CREATE TRIGGER live_provenance_root_no_update
        BEFORE UPDATE ON live_provenance_root
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_provenance_root_no_delete",
        """
        CREATE TRIGGER live_provenance_root_no_delete
        BEFORE DELETE ON live_provenance_root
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


def _fetch(
    conn: sqlite3.Connection,
    asset_class: object,
    asset_id: object,
) -> tuple[object, ...] | None:
    if type(asset_class) is not str or type(asset_id) is not str:
        return None
    if asset_class == "" or asset_id == "":
        return None
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (asset_class, asset_id)).fetchone()


def _same(
    row: tuple[object, ...],
    *,
    asset_class: object,
    asset_id: object,
    root_event_id: object,
    root_type: object,
    destroyed: object,
    root_kept: object,
) -> bool:
    if type(root_event_id) is not str or type(root_type) is not str:
        return False
    if type(destroyed) is not bool or type(root_kept) is not bool:
        return False
    return (
        row[0] == asset_class
        and row[1] == asset_id
        and row[2] == root_event_id
        and row[3] == root_type
        and row[4] == int(destroyed)
        and row[5] == int(root_kept)
    )


def store_provenance_root(
    conn: sqlite3.Connection,
    *,
    asset_class: str,
    asset_id: str,
    root_event_id: str,
    root_type: str,
    destroyed: bool = False,
    root_kept: bool = True,
    computes_split: bool = False,
) -> dict[str, object]:
    """Store one root. The same root does not write again."""
    stored = _fetch(conn, asset_class, asset_id)
    same = stored is not None and _same(
        stored,
        asset_class=asset_class,
        asset_id=asset_id,
        root_event_id=root_event_id,
        root_type=root_type,
        destroyed=destroyed,
        root_kept=root_kept,
    )
    accepted = check_provenance_root(
        asset_class=asset_class,
        asset_id=asset_id,
        root_event_id=root_event_id,
        root_type=root_type,
        existing_root=stored is not None and not same,
        destroyed=destroyed,
        root_kept=root_kept,
        computes_split=computes_split,
    )
    if same:
        return accepted
    if type(destroyed) is not bool or type(root_kept) is not bool:
        raise ProvenanceRootError("root_erased")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            accepted["asset_class"],
            accepted["asset_id"],
            accepted["root_event_id"],
            accepted["root_type"],
            int(destroyed),
            int(root_kept),
        ),
    )
    return accepted
