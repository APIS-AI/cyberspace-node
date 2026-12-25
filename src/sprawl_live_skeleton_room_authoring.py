"""Store one live skeleton room authoring step after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A step is written only after check_skeleton_room_authoring accepts it.
This module does not copy those rules.
The check returns the operation, the room id, and the accepted bit, so those
stay on the row.
The check does not return a kind, a node id, a title, an authority, a
geometry, an access envelope, a timestamp, a legal bit, an overlap bit,
a readable bit, or a stored bit.
The row records the kind, the operation, the room id, the accepted bit,
and that the row is readable.
The kind is skeleton_room_authoring.
The accepted bit is true.
Sections 8.2 and 8.3 are the required room fields and the authoring
operations.
The operations are create a room from valid seed geometry, expand or grow
a room, edit room metadata, and inspect room geometry.
Illegal overlap and out-of-bounds growth are refusals.
The node id, the title, the authority, the geometry, the access envelope,
the timestamps, the legal bit, and the overlap bit stay off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the operation and the room id.
The same operation and room do not write again.
A different title, node, authority, geometry, envelope, timestamp, legal
bit, or overlap bit does not write again.
Those values are not the row.
The four operations are create_seed, grow, edit_metadata, and
inspect_geometry.
A different operation is another row.
A different room is another row.
An operation of only spaces is not a row.
A case-different operation is not a row.
An empty operation is not a row.
A room of only spaces is a row when the check accepts it.
An empty room is not a row.
A different accepted bit for that step is history_rewrite and leaves
the row.
A different readable bit for that step is history_rewrite and leaves
the row.
A kind that is not skeleton room authoring returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton room authoring returns
without a write.
A kind that is a string subclass of skeleton room authoring is
history_rewrite.
A returned operation that is missing, not a string, empty, a string
subclass, or not one of the four is history_rewrite.
A string subclass is not a string.
A string subclass of a known operation passes the check and is
history_rewrite.
It is not a row.
A returned room id that is missing, not a string, empty, or a string
subclass is history_rewrite.
A string subclass of a room id passes the check and is history_rewrite.
It is not a row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a node id, a title, an authority, a geometry, an
access envelope, a timestamp, a legal bit, an overlap bit, a balance,
a SOL hold, an internal economy, or plugin object semantics is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a field that stays off the row still records the
row when the operation and the room id are plain strings.
The subclass does not stay on the row.
An empty field is field_missing.
A string subclass of an empty field is field_missing.
A field that is not a string is field_missing.
A legal bit that is not a bool is field_missing.
An overlap bit that is not a bool is field_missing.
An operation that is not one of the four is op_unknown.
An operation of only spaces is op_unknown.
A case-different operation is op_unknown.
A string subclass of an unknown operation is op_unknown.
The check refuses it.
It is not a row.
Overlap on a seed or a growth is overlap_rejected.
That refusal is checked before the legal bit.
An illegal seed is seed_rejected.
An illegal growth is growth_rejected.
An illegal metadata edit or geometry inspect is edit_rejected.
Overlap on a metadata edit or a geometry inspect is not that refusal.
A missing field, an unknown operation, an overlap, an illegal seed, an
illegal growth, and an illegal edit write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a step is valid.
It does not create a room.
It does not store a node id, a title, an authority, a geometry, an
access envelope, or a timestamp.
It does not store a private key.
The claim is readable.
The operation is one section 8.3 authoring operation.
The room id is the section 8.2 room id the check returned.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_room_authoring import (
    ObservationError,
    check_skeleton_room_authoring,
)

_TABLE = "live_skeleton_room_authoring"
_KIND = "skeleton_room_authoring"
_OPS = frozenset(
    {
        "create_seed",
        "grow",
        "edit_metadata",
        "inspect_geometry",
    }
)
_CLOSED = (
    "node_id",
    "title",
    "authority",
    "geometry",
    "access_envelope",
    "created_at",
    "updated_at",
    "legal",
    "overlap",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_room_authoring (
    kind TEXT NOT NULL,
    operation TEXT NOT NULL,
    room_id TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, operation, room_id)
)
"""

_INSERT = """
INSERT INTO live_skeleton_room_authoring (
    kind, operation, room_id, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, operation, room_id, accepted, readable
FROM live_skeleton_room_authoring
WHERE kind = ? AND operation = ? AND room_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_room_authoring table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_room_authoring_no_update",
        """
        CREATE TRIGGER live_skeleton_room_authoring_no_update
        BEFORE UPDATE ON live_skeleton_room_authoring
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_room_authoring_no_delete",
        """
        CREATE TRIGGER live_skeleton_room_authoring_no_delete
        BEFORE DELETE ON live_skeleton_room_authoring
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
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _authoring_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    operation = accepted.get("operation")
    if type(operation) is not str or operation not in _OPS:
        raise ObservationError("history_rewrite")
    room_id = accepted.get("room_id")
    if type(room_id) is not str or room_id == "":
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        operation,
        room_id,
        1,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_skeleton_room_authoring(
    conn: sqlite3.Connection,
    *,
    operation: object,
    room_id: object,
    node_id: object,
    title: object,
    authority: object,
    geometry: object,
    access_envelope: object,
    created_at: object,
    updated_at: object,
    legal: object,
    overlap: object = False,
) -> dict[str, object]:
    """Store one accepted step. The same operation and room do not write again."""
    accepted = check_skeleton_room_authoring(
        operation=operation,
        room_id=room_id,
        node_id=node_id,
        title=title,
        authority=authority,
        geometry=geometry,
        access_envelope=access_envelope,
        created_at=created_at,
        updated_at=updated_at,
        legal=legal,
        overlap=overlap,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _authoring_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
