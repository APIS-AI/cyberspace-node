"""Store one live public entry after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A public entry is written only after check_public_entry accepts it.
This module does not copy those rules.
The row records the named parcel or room, the point, and that the
entry is eligible: the named target is present, the point is inside,
the target is public, arrivals are open, and the handshake succeeded.
Title text, a node-local listed claim, and the main parcel id are not stored.
The same target does not write again.
A different eligibility fact for that target is history_rewrite
and leaves the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not decide a directory listing.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping

from sprawl_parcel_entry import ParcelEntryError, check_public_entry

_TABLE = "live_public_entry"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_public_entry (
    parcel_id TEXT NOT NULL,
    room_id TEXT NOT NULL,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    z INTEGER NOT NULL,
    target_present INTEGER NOT NULL,
    inside INTEGER NOT NULL,
    is_public INTEGER NOT NULL,
    arrivals_open INTEGER NOT NULL,
    handshake_ok INTEGER NOT NULL,
    eligible INTEGER NOT NULL,
    listed INTEGER NOT NULL,
    used_title INTEGER NOT NULL,
    main_parcel_required INTEGER NOT NULL,
    listed_by_node INTEGER NOT NULL,
    PRIMARY KEY (parcel_id, room_id, x, y, z)
)
"""

_INSERT = """
INSERT INTO live_public_entry (
    parcel_id, room_id, x, y, z, target_present, inside, is_public,
    arrivals_open, handshake_ok, eligible, listed, used_title,
    main_parcel_required, listed_by_node
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT parcel_id, room_id, x, y, z, target_present, inside, is_public,
       arrivals_open, handshake_ok, eligible, listed, used_title,
       main_parcel_required, listed_by_node
FROM live_public_entry
WHERE parcel_id = ? AND room_id = ? AND x = ? AND y = ? AND z = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_public_entry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_public_entry_no_update",
        """
        CREATE TRIGGER live_public_entry_no_update
        BEFORE UPDATE ON live_public_entry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_public_entry_no_delete",
        """
        CREATE TRIGGER live_public_entry_no_delete
        BEFORE DELETE ON live_public_entry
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


def _label(target: Mapping[str, object], key: str) -> str:
    if key not in target:
        return ""
    value = target[key]
    if value is None or (type(value) is str and value == ""):
        return ""
    if type(value) is str:
        return value
    return repr(value)


def _fetch(
    conn: sqlite3.Connection,
    parcel_id: str,
    room_id: str,
    x: object,
    y: object,
    z: object,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (parcel_id, room_id, x, y, z)).fetchone()


def _same(row: tuple[object, ...], accepted: dict[str, object]) -> bool:
    return (
        row[5] == 1
        and row[6] == 1
        and row[7] == 1
        and row[8] == 1
        and row[9] == 1
        and row[10] == _bit(accepted["eligible"])
        and row[11] == _bit(accepted["listed"])
        and row[12] == _bit(accepted["used_title"])
        and row[13] == _bit(accepted["main_parcel_required"])
        and row[14] == _bit(accepted["listed_by_node"])
    )


def store_public_entry(
    conn: sqlite3.Connection,
    *,
    target: object,
    parcel_exists: bool,
    room_exists: bool,
    inside: bool,
    public: bool,
    accepts_arrivals: bool,
    handshake_ok: bool,
    title: str = "",
    node_claims_listed: bool = False,
    main_parcel_id: object = None,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one eligible public entry. The same target does not write again."""
    accepted = check_public_entry(
        target=target,
        parcel_exists=parcel_exists,
        room_exists=room_exists,
        inside=inside,
        public=public,
        accepts_arrivals=accepts_arrivals,
        handshake_ok=handshake_ok,
        title=title,
        node_claims_listed=node_claims_listed,
        main_parcel_id=main_parcel_id,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if not isinstance(target, Mapping):
        raise ParcelEntryError("target_missing")
    parcel_id = _label(target, "parcel_id")
    room_id = _label(target, "room_id")
    x = target["x"]
    y = target["y"]
    z = target["z"]
    stored = _fetch(conn, parcel_id, room_id, x, y, z)
    if stored is not None:
        if _same(stored, accepted):
            return accepted
        raise ParcelEntryError("history_rewrite")
    ensure_schema(conn)
    conn.execute(
        _INSERT,
        (
            parcel_id,
            room_id,
            x,
            y,
            z,
            1,
            1,
            1,
            1,
            1,
            _bit(accepted["eligible"]),
            _bit(accepted["listed"]),
            _bit(accepted["used_title"]),
            _bit(accepted["main_parcel_required"]),
            _bit(accepted["listed_by_node"]),
        ),
    )
    return accepted
