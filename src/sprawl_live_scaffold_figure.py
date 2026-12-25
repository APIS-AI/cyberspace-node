"""Store one live scaffold figure after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A figure is written only after check_scaffold_figure accepts it.
This module does not copy those rules.
The check returns kind scaffold_figure, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold shell row.
The table is live_scaffold_figure.
This is not live_scaffold_shell.
This store does not call that store.
This store does not call the provenance store.
The shell row is not replaced.
A participant is an id and a position.
A short status may sit beside that.
status stays on the row.
It may be null.
A missing status is history_rewrite.
An empty status is history_rewrite.
A string subclass of that status is history_rewrite.
articulates stays on the row as false and is not the key.
A true articulates is history_rewrite.
A missing articulates still records as false.
A joint count, a movement mode, a yaw, a pitch, and a look target stay off the card.
A planted one of those is history_rewrite.
The three coordinates stay on the row.
Each one is stored so an int and the same float are different rows.
Uniqueness is node_id, participant_id, the three coordinates, and status.
The same six do not write again.
The check does not articulate.
This store does not articulate.
A missing kind still records as scaffold_figure.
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
It does not articulate.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_scaffold_figure import ObservationError, check_scaffold_figure

_TABLE = "live_scaffold_figure"
_KIND = "scaffold_figure"
_COORDS = (
    "x",
    "y",
    "z",
)
_FALSE = (
    "articulates",
)
_OFF_CARD = (
    "joints",
    "movement_mode",
    "yaw",
    "pitch",
    "look_target",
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
CREATE TABLE IF NOT EXISTS live_scaffold_figure (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    participant_id TEXT NOT NULL,
    x BLOB NOT NULL,
    y BLOB NOT NULL,
    z BLOB NOT NULL,
    status TEXT,
    articulates INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_figure (
    kind,
    node_id,
    participant_id,
    x,
    y,
    z,
    status,
    articulates,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    participant_id,
    x,
    y,
    z,
    status,
    articulates,
    accepted,
    readable
FROM live_scaffold_figure
WHERE node_id = ?
  AND participant_id = ?
  AND x IS ?
  AND y IS ?
  AND z IS ?
  AND status IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_figure table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_figure_no_update",
        """
        CREATE TRIGGER live_scaffold_figure_no_update
        BEFORE UPDATE ON live_scaffold_figure
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_figure_no_delete",
        """
        CREATE TRIGGER live_scaffold_figure_no_delete
        BEFORE DELETE ON live_scaffold_figure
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


def _status(accepted: dict[str, object]) -> str | None:
    if "status" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["status"]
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


def _figure_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    participant_id = _plain(accepted, "participant_id")
    _off_card(accepted)
    packed = _coords(accepted)
    status = _status(accepted)
    articulates = _false_bit(accepted, "articulates")
    return (
        kind,
        node_id,
        participant_id,
        *packed,
        status,
        articulates,
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_figure(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    participant_id: object,
    x: object,
    y: object,
    z: object,
    status: object = None,
    joints: object = None,
    movement_mode: object = None,
    yaw: object = None,
    pitch: object = None,
    look_target: object = None,
    articulates: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted figure. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_figure(
        node_id=node_id,
        participant_id=participant_id,
        x=x,
        y=y,
        z=z,
        status=status,
        joints=joints,
        movement_mode=movement_mode,
        yaw=yaw,
        pitch=pitch,
        look_target=look_target,
        articulates=articulates,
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
    key = _figure_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
