"""Store one live scaffold object after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An object is written only after check_scaffold_object accepts it.
This module does not copy those rules.
The check returns kind scaffold_object, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold figure row.
The table is live_scaffold_object.
This is not live_scaffold_figure.
This store does not call that store.
This store does not call the shell store.
The figure row is not replaced.
The check argument kind is the object's own label.
The accepted result stores that label as object_kind.
The row kind is scaffold_object.
The label is not stored in the kind column.
An object keeps that label, its owner, and its position.
object_kind and owner_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
An artifact pointer names a public shard and may be null.
artifact_pointer stays on the row and is the key.
A missing artifact_pointer is history_rewrite.
An empty pointer is history_rewrite.
A string subclass of that pointer is history_rewrite.
fetches stays on the row as false and is not the key.
A true fetches is history_rewrite.
A missing fetches still records as false.
A render primitive and a rotation stay off the card.
A planted one of those is history_rewrite.
mesh, texture, and rasterizes stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
Those four are not the key.
A different one of those for the same eight is history_rewrite.
The three coordinates stay on the row.
Each one is stored so an int and the same float are different rows.
Uniqueness is node_id, object_id, object_kind, owner_id, the three coordinates, and artifact_pointer.
The same eight do not write again.
The check does not rasterize.
This store does not rasterize.
The check does not fetch the shard.
This store does not fetch the shard.
A missing kind still records as scaffold_object.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not rasterize.
It does not fetch.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_scaffold_object import ObservationError, check_scaffold_object

_TABLE = "live_scaffold_object"
_KIND = "scaffold_object"
_COORDS = (
    "x",
    "y",
    "z",
)
_FALSE = (
    "fetches",
    "mesh",
    "texture",
    "rasterizes",
)
_OFF_CARD = (
    "primitive",
    "rotation",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_object (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    object_id TEXT NOT NULL,
    object_kind TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    x BLOB NOT NULL,
    y BLOB NOT NULL,
    z BLOB NOT NULL,
    artifact_pointer TEXT,
    fetches INTEGER NOT NULL,
    mesh INTEGER NOT NULL,
    texture INTEGER NOT NULL,
    rasterizes INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_object (
    kind,
    node_id,
    object_id,
    object_kind,
    owner_id,
    x,
    y,
    z,
    artifact_pointer,
    fetches,
    mesh,
    texture,
    rasterizes,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    object_id,
    object_kind,
    owner_id,
    x,
    y,
    z,
    artifact_pointer,
    fetches,
    mesh,
    texture,
    rasterizes,
    accepted,
    readable
FROM live_scaffold_object
WHERE node_id = ?
  AND object_id = ?
  AND object_kind = ?
  AND owner_id = ?
  AND x IS ?
  AND y IS ?
  AND z IS ?
  AND artifact_pointer IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_object table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_object_no_update",
        """
        CREATE TRIGGER live_scaffold_object_no_update
        BEFORE UPDATE ON live_scaffold_object
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_object_no_delete",
        """
        CREATE TRIGGER live_scaffold_object_no_delete
        BEFORE DELETE ON live_scaffold_object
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
            raise ObservationError("history_rewrite")


def _off_card(accepted: dict[str, object]) -> None:
    for name in _OFF_CARD:
        if name in accepted and accepted[name] is not None:
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _pointer(accepted: dict[str, object]) -> str | None:
    if "artifact_pointer" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["artifact_pointer"]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _pack(value: object) -> bytes:
    if type(value) is int:
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value):
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _coords(accepted: dict[str, object]) -> tuple[bytes, ...]:
    packed: list[bytes] = []
    for name in _COORDS:
        if name not in accepted:
            raise ObservationError("history_rewrite")
        packed.append(_pack(accepted[name]))
    return tuple(packed)


def _object_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    object_id = _plain(accepted, "object_id")
    object_kind = _plain(accepted, "object_kind")
    owner_id = _plain(accepted, "owner_id")
    _off_card(accepted)
    packed = _coords(accepted)
    pointer = _pointer(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        object_id,
        object_kind,
        owner_id,
        *packed,
        pointer,
        flags[0],
        flags[1],
        flags[2],
        flags[3],
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:9]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_object(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    object_id: object,
    kind: object,
    owner_id: object,
    x: object,
    y: object,
    z: object,
    artifact_pointer: object = None,
    primitive: object = None,
    rotation: object = None,
    mesh: object = False,
    texture: object = False,
    rasterizes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted object. The same eight do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_object(
        node_id=node_id,
        object_id=object_id,
        kind=kind,
        owner_id=owner_id,
        x=x,
        y=y,
        z=z,
        artifact_pointer=artifact_pointer,
        primitive=primitive,
        rotation=rotation,
        mesh=mesh,
        texture=texture,
        rasterizes=rasterizes,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _object_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
