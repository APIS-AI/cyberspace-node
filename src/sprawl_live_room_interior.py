"""Store one live room interior after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_room_interior accepts it.
This module does not copy those rules.
The check does not return kind.
A missing kind still records as room_interior.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
The check does not return readable, stored, or an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_room_interior.
The table is append only.
This is not the parcel face row.
This store does not call that store.
The face row is not replaced.
This store does not call the seed check, the growth check, or the membership
check.
A room is a built interior inside one parcel.
The parcel face is not the shell.
The record stays readable.
room_id and parcel_id stay on the row and are the key.
A missing room_id or parcel_id is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
A whitespace one of those is its own row.
A value whose type is not str is history_rewrite.
None is history_rewrite.
The same two do not write again.
A different room or parcel is another row.
This store does not copy the empty room rule, the outside parcel rule, or the
spans parcels rule.
A return whose room_id is a non-empty plain string is that row.
A return whose parcel_id is a non-empty plain string is that row.
The store does not refuse that non-empty plain string again.
canonical stays on the row as occupied_cell and is not the key.
A missing canonical still records as occupied_cell.
A canonical that is not that plain string is history_rewrite.
A string subclass of that canonical is history_rewrite.
A different canonical for the same two is history_rewrite.
parcel_face_is_shell stays on the row as false and is not the key.
A missing parcel_face_is_shell still records as false.
True parcel_face_is_shell, or a parcel_face_is_shell that is not false, is
history_rewrite.
A different parcel_face_is_shell for the same two is history_rewrite.
holds_sol, writes_balance, and routes_sol stay off the row.
The check returns each false.
A missing one of those still records.
True, or a value that is not false, is history_rewrite.
The cells and the parcel list stay off the row.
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
The check does not store the room and it does not join.
This store does not store the room and it does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_parcel_geometry import ParcelGeometryError, check_room_interior

_TABLE = "live_room_interior"
_KIND = "room_interior"
_CANONICAL = "occupied_cell"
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
CREATE TABLE IF NOT EXISTS live_room_interior (
    kind TEXT NOT NULL,
    room_id TEXT NOT NULL,
    parcel_id TEXT NOT NULL,
    canonical TEXT NOT NULL,
    parcel_face_is_shell INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_room_interior (
    kind,
    room_id,
    parcel_id,
    canonical,
    parcel_face_is_shell,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    room_id,
    parcel_id,
    canonical,
    parcel_face_is_shell,
    accepted,
    readable
FROM live_room_interior
WHERE room_id = ?
  AND parcel_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_room_interior table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_room_interior_no_update",
        """
        CREATE TRIGGER live_room_interior_no_update
        BEFORE UPDATE ON live_room_interior
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_room_interior_no_delete",
        """
        CREATE TRIGGER live_room_interior_no_delete
        BEFORE DELETE ON live_room_interior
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


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ParcelGeometryError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ParcelGeometryError("history_rewrite")
    return value


def _canonical(accepted: dict[str, object]) -> str:
    if "canonical" not in accepted:
        return _CANONICAL
    value = accepted["canonical"]
    if type(value) is not str or value != _CANONICAL:
        raise ParcelGeometryError("history_rewrite")
    return _CANONICAL


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ParcelGeometryError("history_rewrite")
    return 0


def _room_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _text(accepted, "room_id"),
        _text(accepted, "parcel_id"),
        _canonical(accepted),
        _false_bit(accepted, "parcel_face_is_shell"),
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


def store_room_interior(
    conn: sqlite3.Connection,
    *,
    room_id: object,
    cells: object,
    parcels: object,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted interior. The same room and parcel do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ParcelGeometryError("bad_store")
    accepted = check_room_interior(
        room_id=room_id,
        cells=cells,
        parcels=parcels,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ParcelGeometryError("history_rewrite")
    _no_balance(accepted)
    key = _room_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ParcelGeometryError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
