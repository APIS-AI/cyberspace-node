"""Store one live scaffold shell after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A shell is written only after check_scaffold_shell accepts it.
This module does not copy those rules.
The check returns kind scaffold_shell, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold provenance row.
The table is live_scaffold_shell.
This is not live_scaffold_provenance.
This store does not call that store.
This store does not call the ghost store.
The provenance row is not replaced.
The room shell is the bounds on the current room card.
A flat or inverted box is refused.
Wall thickness, a mesh, RGB planes, and a frame rate stay off the card.
extrudes, mesh, and planes stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
Those three are not the key.
A different one of those for the same eight is history_rewrite.
The six bounds stay on the row.
Each one is stored so an int and the same float are different rows.
Uniqueness is node_id, room_id, and the six bounds.
The same eight do not write again.
The check does not extrude.
This store does not extrude.
A missing kind still records as scaffold_shell.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not extrude.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_scaffold_shell import ObservationError, check_scaffold_shell

_TABLE = "live_scaffold_shell"
_KIND = "scaffold_shell"
_BOUNDS = (
    "min_x",
    "min_y",
    "min_z",
    "max_x",
    "max_y",
    "max_z",
)
_FALSE = (
    "extrudes",
    "mesh",
    "planes",
)
_OFF_CARD = (
    "thickness",
    "frame_rate",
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
CREATE TABLE IF NOT EXISTS live_scaffold_shell (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    room_id TEXT NOT NULL,
    min_x BLOB NOT NULL,
    min_y BLOB NOT NULL,
    min_z BLOB NOT NULL,
    max_x BLOB NOT NULL,
    max_y BLOB NOT NULL,
    max_z BLOB NOT NULL,
    extrudes INTEGER NOT NULL,
    mesh INTEGER NOT NULL,
    planes INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_shell (
    kind,
    node_id,
    room_id,
    min_x,
    min_y,
    min_z,
    max_x,
    max_y,
    max_z,
    extrudes,
    mesh,
    planes,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    room_id,
    min_x,
    min_y,
    min_z,
    max_x,
    max_y,
    max_z,
    extrudes,
    mesh,
    planes,
    accepted,
    readable
FROM live_scaffold_shell
WHERE node_id = ?
  AND room_id = ?
  AND min_x IS ?
  AND min_y IS ?
  AND min_z IS ?
  AND max_x IS ?
  AND max_y IS ?
  AND max_z IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_shell table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_shell_no_update",
        """
        CREATE TRIGGER live_scaffold_shell_no_update
        BEFORE UPDATE ON live_scaffold_shell
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_shell_no_delete",
        """
        CREATE TRIGGER live_scaffold_shell_no_delete
        BEFORE DELETE ON live_scaffold_shell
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


def _pack(value: object) -> bytes:
    if type(value) is int:
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value):
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _bounds(accepted: dict[str, object]) -> tuple[bytes, ...]:
    packed: list[bytes] = []
    for name in _BOUNDS:
        if name not in accepted:
            raise ObservationError("history_rewrite")
        packed.append(_pack(accepted[name]))
    return tuple(packed)


def _shell_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    room_id = _plain(accepted, "room_id")
    _off_card(accepted)
    packed = _bounds(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        room_id,
        *packed,
        flags[0],
        flags[1],
        flags[2],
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


def store_scaffold_shell(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    room_id: object,
    min_x: object,
    min_y: object,
    min_z: object,
    max_x: object,
    max_y: object,
    max_z: object,
    thickness: object = None,
    frame_rate: object = None,
    mesh: object = False,
    planes: object = False,
    extrudes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted shell. The same eight do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_shell(
        node_id=node_id,
        room_id=room_id,
        min_x=min_x,
        min_y=min_y,
        min_z=min_z,
        max_x=max_x,
        max_y=max_y,
        max_z=max_z,
        thickness=thickness,
        frame_rate=frame_rate,
        mesh=mesh,
        planes=planes,
        extrudes=extrudes,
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
    key = _shell_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
