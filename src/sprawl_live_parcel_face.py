"""Store one live parcel face after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_parcel_face accepts it.
This module does not copy those rules.
The check does not return kind.
A missing kind still records as parcel_face.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
The check does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_parcel_face.
The table is append only.
This is not the parcel occupancy row.
This store does not call that store.
The parcel row is not replaced.
This store does not call the seed check, the growth check, the membership
check, or the room interior check.
A public face does not stop a move.
The record stays readable.
source_parcel_id and parcel_id stay on the row and are the key.
Either one may be None when the cell is not inside a parcel.
A missing one of those is history_rewrite.
None is a stored id.
An empty string is history_rewrite.
A string subclass is history_rewrite.
A whitespace string is its own row.
A value whose type is not str and is not None is history_rewrite.
The same two do not write again.
A different source or landing is another row.
This store does not copy the face step, the sealed wall, or the private entry.
A return whose source_parcel_id is a non-empty plain string is that row.
A return whose parcel_id is a non-empty plain string is that row.
The store does not refuse that non-empty plain string again.
changed stays on the row and is not the key.
There is no single default.
A missing changed is history_rewrite.
A value whose type is not bool is history_rewrite.
A different changed for the same two is history_rewrite.
The store does not recompute changed from the ids.
face_blocks stays on the row as false and is not the key.
A missing face_blocks still records as false.
True face_blocks, or a face_blocks that is not false, is history_rewrite.
A different face_blocks for the same two is history_rewrite.
sealed stays on the row as false and is not the key.
A missing sealed still records as false.
True sealed, or a sealed that is not false, is history_rewrite.
A different sealed for the same two is history_rewrite.
holds_sol, writes_balance, and routes_sol stay off the row.
The check returns each false.
A missing one of those still records.
True, or a value that is not false, is history_rewrite.
The source cell, the destination cell, the parcel list, the sealed walls,
and the private flags stay off the row.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
The check returns stored false.
A stored bit on the return whose type is not bool returns the result without
a write.
stored true on the return is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The check does not store the move and it does not join.
This store does not store the move and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_geometry import ParcelGeometryError, check_parcel_face

_TABLE = "live_parcel_face"
_KIND = "parcel_face"
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "credit_is_balance",
    "deleted",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_parcel_face (
    kind TEXT NOT NULL,
    source_parcel_id TEXT,
    parcel_id TEXT,
    changed INTEGER NOT NULL,
    face_blocks INTEGER NOT NULL,
    sealed INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_parcel_face (
    kind,
    source_parcel_id,
    parcel_id,
    changed,
    face_blocks,
    sealed,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    source_parcel_id,
    parcel_id,
    changed,
    face_blocks,
    sealed,
    accepted,
    readable
FROM live_parcel_face
WHERE source_parcel_id IS ?
  AND parcel_id IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_parcel_face table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_parcel_face_no_update",
        """
        CREATE TRIGGER live_parcel_face_no_update
        BEFORE UPDATE ON live_parcel_face
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_parcel_face_no_delete",
        """
        CREATE TRIGGER live_parcel_face_no_delete
        BEFORE DELETE ON live_parcel_face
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _OFF:
        if name in accepted and accepted[name] is not False:
            raise ParcelGeometryError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ParcelGeometryError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ParcelGeometryError("history_rewrite")
    return 1


def _parcel(accepted: dict[str, object], field: str) -> str | None:
    if field not in accepted:
        raise ParcelGeometryError("history_rewrite")
    value = accepted[field]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ParcelGeometryError("history_rewrite")
    return value


def _changed(accepted: dict[str, object]) -> int:
    if "changed" not in accepted:
        raise ParcelGeometryError("history_rewrite")
    value = accepted["changed"]
    if type(value) is not bool:
        raise ParcelGeometryError("history_rewrite")
    if value is True:
        return 1
    return 0


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ParcelGeometryError("history_rewrite")
    return 0


def _face_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _parcel(accepted, "source_parcel_id"),
        _parcel(accepted, "parcel_id"),
        _changed(accepted),
        _false_bit(accepted, "face_blocks"),
        _false_bit(accepted, "sealed"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:3]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_parcel_face(
    conn: sqlite3.Connection,
    *,
    source: object,
    destination: object,
    parcels: object,
    destination_private: object,
    destination_admitted: object,
    sealed_walls: object,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted face. The same source and landing do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ParcelGeometryError("bad_store")
    accepted = check_parcel_face(
        source=source,
        destination=destination,
        parcels=parcels,
        destination_private=destination_private,
        destination_admitted=destination_admitted,
        sealed_walls=sealed_walls,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ParcelGeometryError("history_rewrite")
    _no_balance(accepted)
    key = _face_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ParcelGeometryError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
