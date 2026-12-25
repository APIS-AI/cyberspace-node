"""Store one live movement reading after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A reading is written only after check_movement_state accepts it.
This module does not copy those rules.
The row records the node, the position, the room, and the moment.
A null room is open node space.
An int and a float stay distinct, so the coordinates and the moment are text.
The same reading does not write again.
A different position, room, or moment keeps its own row.
A different readable bit on that same row is history_rewrite and leaves the row.
The geometry flag and the cache flag stay off the row.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not move the participant.
"""

from __future__ import annotations

import sqlite3

from sprawl_movement_state import ObservationError, check_movement_state

_TABLE = "live_movement_state"
_QUIET = ("stored", "holds_sol", "writes_balance", "routes_sol")
_FIELDS = (
    "node_id",
    "position_x",
    "position_y",
    "position_z",
    "current_room_id",
    "last_movement_at",
    "readable",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_movement_state (
    node_id TEXT NOT NULL,
    position_x_kind TEXT NOT NULL,
    position_x_text TEXT NOT NULL,
    position_y_kind TEXT NOT NULL,
    position_y_text TEXT NOT NULL,
    position_z_kind TEXT NOT NULL,
    position_z_text TEXT NOT NULL,
    room_open INTEGER NOT NULL,
    current_room_id TEXT NOT NULL,
    moved_kind TEXT NOT NULL,
    moved_text TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        node_id,
        position_x_kind, position_x_text,
        position_y_kind, position_y_text,
        position_z_kind, position_z_text,
        room_open, current_room_id,
        moved_kind, moved_text
    )
)
"""

_INSERT = """
INSERT INTO live_movement_state (
    node_id,
    position_x_kind, position_x_text,
    position_y_kind, position_y_text,
    position_z_kind, position_z_text,
    room_open, current_room_id,
    moved_kind, moved_text,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT node_id,
       position_x_kind, position_x_text,
       position_y_kind, position_y_text,
       position_z_kind, position_z_text,
       room_open, current_room_id,
       moved_kind, moved_text,
       readable
FROM live_movement_state
WHERE node_id = ?
  AND position_x_kind = ? AND position_x_text = ?
  AND position_y_kind = ? AND position_y_text = ?
  AND position_z_kind = ? AND position_z_text = ?
  AND room_open = ? AND current_room_id = ?
  AND moved_kind = ? AND moved_text = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_movement_state table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_movement_state_no_update",
        """
        CREATE TRIGGER live_movement_state_no_update
        BEFORE UPDATE ON live_movement_state
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_movement_state_no_delete",
        """
        CREATE TRIGGER live_movement_state_no_delete
        BEFORE DELETE ON live_movement_state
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


def _number_key(value: object) -> tuple[str, str] | None:
    if type(value) is int:
        return ("int", str(value))
    if type(value) is float:
        return ("float", repr(value))
    return None


def _room_key(value: object) -> tuple[int, str] | None:
    if value is None:
        return (1, "")
    if type(value) is str:
        return (0, value)
    return None


def _moment_key(value: object) -> tuple[str, str] | None:
    if type(value) is str and value != "":
        return ("text", value)
    if type(value) is int:
        return ("int", str(value))
    if type(value) is float:
        return ("float", repr(value))
    return None


def _reading_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    if accepted.get("kind") != "movement_state":
        return None
    for name in _FIELDS:
        if name not in accepted:
            return None
    node = accepted["node_id"]
    if type(node) is not str or node == "":
        return None
    x_key = _number_key(accepted["position_x"])
    y_key = _number_key(accepted["position_y"])
    z_key = _number_key(accepted["position_z"])
    room_key = _room_key(accepted["current_room_id"])
    moment_key = _moment_key(accepted["last_movement_at"])
    readable = accepted["readable"]
    if (
        x_key is None
        or y_key is None
        or z_key is None
        or room_key is None
        or moment_key is None
        or type(readable) is not bool
    ):
        return None
    return (
        node,
        x_key[0],
        x_key[1],
        y_key[0],
        y_key[1],
        z_key[0],
        z_key[1],
        room_key[0],
        room_key[1],
        moment_key[0],
        moment_key[1],
        1 if readable else 0,
    )


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[:-1]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_movement_state(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    position_x: object,
    position_y: object,
    position_z: object,
    current_room_id: object,
    last_movement_at: object,
    derived_from_geometry: object,
    ui_cached: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one reading. The same reading does not write again."""
    accepted = check_movement_state(
        node_id=node_id,  # type: ignore[arg-type]
        position_x=position_x,  # type: ignore[arg-type]
        position_y=position_y,  # type: ignore[arg-type]
        position_z=position_z,  # type: ignore[arg-type]
        current_room_id=current_room_id,  # type: ignore[arg-type]
        last_movement_at=last_movement_at,  # type: ignore[arg-type]
        derived_from_geometry=derived_from_geometry,  # type: ignore[arg-type]
        ui_cached=ui_cached,  # type: ignore[arg-type]
        holds_sol=holds_sol,  # type: ignore[arg-type]
        writes_balance=writes_balance,  # type: ignore[arg-type]
        routes_sol=routes_sol,  # type: ignore[arg-type]
    )
    key = _reading_key(accepted)
    if key is None or not _quiet(accepted):
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
    ):
        raise ObservationError("history_rewrite")
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
