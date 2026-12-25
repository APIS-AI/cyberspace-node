"""Store one live portal asset after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An asset is written only after check_portal_asset accepts it.
This module does not copy those rules.
The row records the kind, the portal, the two parts, and that the row is readable.
The check returns the portal and the parts, so those stay on the row.
The parts count is 2.
The parts count is an int, so it is text.
A bool is not an int. A float is not an int.
Placing stays off the row.
Room edit stays off the row.
A trade before the signature stays off the row.
A rent balance stays off the row.
Possession stays off the row.
An attachment stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the portal.
The same portal does not write again.
Placing both parts with room edit does not change the row.
A false flag does not change the row.
Those bits are not the row.
A portal id of only spaces is stored as given.
An empty portal is not a row.
A different portal is another row.
A different parts value for that portal is history_rewrite and leaves the row.
A different readable bit for that portal is history_rewrite and leaves the row.
A kind that is not portal asset returns without a write.
A portal that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A parts value that is missing, not an int, or not 2 is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names placing, room edit, a trade, a rent, a possession, an
attachment, or a SOL hold is history_rewrite.
A result that names a balance is history_rewrite when that balance is not false.
A bad portal, a bad part count, a place without room edit, an early trade, a
rent balance, a possession that places, an attachment that changes the
footprint, and a dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not trade.
It does not rent.
It does not place.
It does not store placing.
It does not store room edit.
It does not store a trade.
It does not store a rent.
It does not store a possession.
It does not store an attachment.
It does not store a private key.
The claim is readable.
The pair is two parts.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_portal_asset import (
    ObservationError,
    check_portal_asset,
)

_TABLE = "live_portal_asset"
_KIND = "portal_asset"
_PARTS = 2
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "placing",
    "room_edit",
    "trade_before_signature",
    "rent_balance",
    "possession_places",
    "attachment_changes_footprint",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_portal_asset (
    kind TEXT NOT NULL,
    portal_id TEXT NOT NULL,
    parts TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, portal_id)
)
"""

_INSERT = """
INSERT INTO live_portal_asset (
    kind, portal_id, parts, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, portal_id, parts, readable
FROM live_portal_asset
WHERE kind = ? AND portal_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_portal_asset table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_portal_asset_no_update",
        """
        CREATE TRIGGER live_portal_asset_no_update
        BEFORE UPDATE ON live_portal_asset
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_portal_asset_no_delete",
        """
        CREATE TRIGGER live_portal_asset_no_delete
        BEFORE DELETE ON live_portal_asset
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


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _portal(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _parts(value: object) -> str:
    if type(value) is not int or value != _PARTS:
        raise ObservationError("history_rewrite")
    return str(_PARTS)


def _asset_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    portal_id = _portal(accepted.get("portal_id"))
    parts = _parts(accepted.get("parts"))
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        portal_id,
        parts,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_portal_asset(
    conn: sqlite3.Connection,
    *,
    portal_id: object,
    part_count: object,
    placing: object = False,
    room_edit: object = False,
    trade_before_signature: object = False,
    rent_balance: object = False,
    possession_places: object = False,
    attachment_changes_footprint: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one asset. The same portal does not write again."""
    accepted = check_portal_asset(
        portal_id=portal_id,
        part_count=part_count,
        placing=placing,
        room_edit=room_edit,
        trade_before_signature=trade_before_signature,
        rent_balance=rent_balance,
        possession_places=possession_places,
        attachment_changes_footprint=attachment_changes_footprint,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _asset_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
