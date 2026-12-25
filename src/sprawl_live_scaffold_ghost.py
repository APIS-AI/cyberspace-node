"""Store one live scaffold ghost after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A ghost is written only after check_scaffold_ghost accepts it.
This module does not copy those rules.
The check returns kind scaffold_ghost, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold overlay row.
The table is live_scaffold_ghost.
This is not live_scaffold_overlay.
This store does not call that store.
This store does not call the agent store.
The overlay row is not replaced.
Hard facts stay authoritative.
When the ghost and the stored position differ, the presented body is the stored position.
yields is true only when those positions differ.
conflict and yields stay on the row and are not the key.
A different one of those for the same eight is history_rewrite.
A missing one still records as that difference.
presented stays on the row as hard and is not the key.
A presented value that is not that plain string is history_rewrite.
A missing presented still records as hard.
A ghost that overwrites the stored position is refused.
overwrites stays on the row as false and is not the key.
A true overwrites is history_rewrite.
A missing overwrites still records as false.
draws stays on the row as false and is not the key.
A true draws is history_rewrite.
A missing draws still records as false.
Those four are not the key.
The six coordinates stay on the row.
Each one is stored so an int and the same float are different rows.
Uniqueness is node_id, body_id, and the six coordinates.
The same eight do not write again.
The check does not draw.
This store does not draw.
This store does not overwrite the stored position.
A missing kind still records as scaffold_ghost.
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
It does not draw.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_scaffold_ghost import ObservationError, check_scaffold_ghost

_TABLE = "live_scaffold_ghost"
_KIND = "scaffold_ghost"
_PRESENTED = "hard"
_COORDS = (
    "position_x",
    "position_y",
    "position_z",
    "ghost_x",
    "ghost_y",
    "ghost_z",
)
_FALSE = (
    "overwrites",
    "draws",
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
CREATE TABLE IF NOT EXISTS live_scaffold_ghost (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    body_id TEXT NOT NULL,
    position_x BLOB NOT NULL,
    position_y BLOB NOT NULL,
    position_z BLOB NOT NULL,
    ghost_x BLOB NOT NULL,
    ghost_y BLOB NOT NULL,
    ghost_z BLOB NOT NULL,
    conflict INTEGER NOT NULL,
    yields INTEGER NOT NULL,
    presented TEXT NOT NULL,
    overwrites INTEGER NOT NULL,
    draws INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_ghost (
    kind,
    node_id,
    body_id,
    position_x,
    position_y,
    position_z,
    ghost_x,
    ghost_y,
    ghost_z,
    conflict,
    yields,
    presented,
    overwrites,
    draws,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    body_id,
    position_x,
    position_y,
    position_z,
    ghost_x,
    ghost_y,
    ghost_z,
    conflict,
    yields,
    presented,
    overwrites,
    draws,
    accepted,
    readable
FROM live_scaffold_ghost
WHERE node_id = ?
  AND body_id = ?
  AND position_x IS ?
  AND position_y IS ?
  AND position_z IS ?
  AND ghost_x IS ?
  AND ghost_y IS ?
  AND ghost_z IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_ghost table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_ghost_no_update",
        """
        CREATE TRIGGER live_scaffold_ghost_no_update
        BEFORE UPDATE ON live_scaffold_ghost
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_ghost_no_delete",
        """
        CREATE TRIGGER live_scaffold_ghost_no_delete
        BEFORE DELETE ON live_scaffold_ghost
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


def _coords(accepted: dict[str, object]) -> tuple[tuple[bytes, ...], list[object]]:
    packed: list[bytes] = []
    raw: list[object] = []
    for name in _COORDS:
        if name not in accepted:
            raise ObservationError("history_rewrite")
        value = accepted[name]
        raw.append(value)
        packed.append(_pack(value))
    return tuple(packed), raw


def _differs(raw: list[object]) -> bool:
    return raw[0] != raw[3] or raw[1] != raw[4] or raw[2] != raw[5]


def _yield_bits(
    accepted: dict[str, object],
    raw: list[object],
) -> tuple[int, int, str]:
    conflict = _differs(raw)
    if "conflict" in accepted:
        value = accepted["conflict"]
        if type(value) is not bool or value is not conflict:
            raise ObservationError("history_rewrite")
    if "yields" in accepted:
        value = accepted["yields"]
        if type(value) is not bool or value is not conflict:
            raise ObservationError("history_rewrite")
    if "presented" in accepted:
        presented = accepted["presented"]
        if type(presented) is not str or presented != _PRESENTED:
            raise ObservationError("history_rewrite")
    bit = 1 if conflict else 0
    return bit, bit, _PRESENTED


def _ghost_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    body_id = _plain(accepted, "body_id")
    packed, raw = _coords(accepted)
    conflict, yields, presented = _yield_bits(accepted, raw)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        body_id,
        *packed,
        conflict,
        yields,
        presented,
        flags[0],
        flags[1],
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


def store_scaffold_ghost(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    body_id: object,
    hard_x: object,
    hard_y: object,
    hard_z: object,
    ghost_x: object,
    ghost_y: object,
    ghost_z: object,
    yields: object,
    presented: object = "hard",
    overwrites: object = False,
    stores: object = False,
    draws: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted ghost. The same eight do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_ghost(
        node_id=node_id,
        body_id=body_id,
        hard_x=hard_x,
        hard_y=hard_y,
        hard_z=hard_z,
        ghost_x=ghost_x,
        ghost_y=ghost_y,
        ghost_z=ghost_z,
        yields=yields,
        presented=presented,
        overwrites=overwrites,
        stores=stores,
        draws=draws,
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
    key = _ghost_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
