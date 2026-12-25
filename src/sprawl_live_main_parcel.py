"""Store one live main parcel after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A main parcel is written only after check_main_parcel accepts it.
This module does not copy those rules.
The main parcel is not deletable.
A node claim is not directory eligibility.
The same observation does not write again.
A different record for that node is history_rewrite and leaves the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana.
"""

from __future__ import annotations

import sqlite3

from sprawl_main_parcel import MainParcelError, check_main_parcel

_TABLE = "live_main_parcel"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_main_parcel (
    node_id TEXT PRIMARY KEY,
    main_parcel_id TEXT NOT NULL,
    action TEXT NOT NULL,
    would_delete INTEGER NOT NULL,
    parcel_id TEXT,
    trusts_node_claim INTEGER NOT NULL,
    directory_listing_eligible INTEGER NOT NULL,
    listing_decided INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_main_parcel (
    node_id, main_parcel_id, action, would_delete, parcel_id,
    trusts_node_claim, directory_listing_eligible, listing_decided
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT node_id, main_parcel_id, action, would_delete, parcel_id,
       trusts_node_claim, directory_listing_eligible, listing_decided
FROM live_main_parcel
WHERE node_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_main_parcel table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_main_parcel_no_update",
        """
        CREATE TRIGGER live_main_parcel_no_update
        BEFORE UPDATE ON live_main_parcel
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_main_parcel_no_delete",
        """
        CREATE TRIGGER live_main_parcel_no_delete
        BEFORE DELETE ON live_main_parcel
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


def _bit(value: object) -> int:
    if value is True:
        return 1
    return 0


def _text(value: object) -> str | None:
    if type(value) is str and value != "":
        return value
    return None


def _fetch(conn: sqlite3.Connection, node_id: object) -> tuple[object, ...] | None:
    if type(node_id) is not str or node_id == "":
        return None
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (node_id,)).fetchone()


def _same(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[0] == accepted["node_id"]
        and row[1] == accepted["main_parcel_id"]
        and row[2] == accepted["action"]
        and row[3] == _bit(accepted["would_delete"])
        and _text(row[4]) == _text(accepted.get("parcel_id"))
        and row[5] == _bit(accepted["trusts_node_claim"])
        and row[6] == _bit(accepted["directory_listing_eligible"])
        and row[7] == _bit(accepted["listing_decided"])
    )


def store_main_parcel(
    conn: sqlite3.Connection,
    *,
    node_id: str,
    parcels: list[dict[str, object]],
    action: str,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one main parcel. The same observation does not write again."""
    accepted = check_main_parcel(
        node_id=node_id,
        parcels=parcels,
        action=action,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    stored = _fetch(conn, accepted["node_id"])
    if stored is not None:
        if _same(stored, accepted):
            return accepted
        raise MainParcelError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            accepted["node_id"],
            accepted["main_parcel_id"],
            accepted["action"],
            _bit(accepted["would_delete"]),
            _text(accepted.get("parcel_id")),
            _bit(accepted["trusts_node_claim"]),
            _bit(accepted["directory_listing_eligible"]),
            _bit(accepted["listing_decided"]),
        ),
    )
    return accepted
