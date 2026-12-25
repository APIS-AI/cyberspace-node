"""Store one live room resolution after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A resolution is written only after check_room_resolution accepts it.
This module does not copy those rules.
The row records the current room, the prior room, and whether the
position changed rooms, including through a portal.
A null room is open node space. A null prior room is no prior room.
The same resolution does not write again.
A different room, prior room, or transition keeps its own row.
The overlap flag, the geometry flag, and the input room name that
geometry discarded stay off the row.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not move the participant.
"""

from __future__ import annotations

import sqlite3

from sprawl_room_resolution import ObservationError, check_room_resolution

_TABLE = "live_room_resolution"
_QUIET = ("stored", "holds_sol", "writes_balance", "routes_sol")

_CREATE = """
CREATE TABLE IF NOT EXISTS live_room_resolution (
    current_open INTEGER NOT NULL,
    current_room_id TEXT NOT NULL,
    prior_open INTEGER NOT NULL,
    prior_room_id TEXT NOT NULL,
    room_transition INTEGER NOT NULL,
    portal_traversal INTEGER NOT NULL,
    PRIMARY KEY (
        current_open, current_room_id,
        prior_open, prior_room_id,
        room_transition, portal_traversal
    )
)
"""

_INSERT = """
INSERT INTO live_room_resolution (
    current_open, current_room_id,
    prior_open, prior_room_id,
    room_transition, portal_traversal
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT current_open, current_room_id,
       prior_open, prior_room_id,
       room_transition, portal_traversal
FROM live_room_resolution
WHERE current_open = ? AND current_room_id = ?
  AND prior_open = ? AND prior_room_id = ?
  AND room_transition = ? AND portal_traversal = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_room_resolution table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_room_resolution_no_update",
        """
        CREATE TRIGGER live_room_resolution_no_update
        BEFORE UPDATE ON live_room_resolution
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_room_resolution_no_delete",
        """
        CREATE TRIGGER live_room_resolution_no_delete
        BEFORE DELETE ON live_room_resolution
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


def _room_key(value: object) -> tuple[int, str] | None:
    if value is None:
        return (1, "")
    if type(value) is str:
        return (0, value)
    return None


def _bit(value: object) -> int | None:
    if type(value) is bool:
        return 1 if value else 0
    return None


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _resolution_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    if accepted.get("kind") != "room_resolution":
        return None
    current = _room_key(accepted.get("current_room_id"))
    prior = _room_key(accepted.get("prior_room_id"))
    transition = _bit(accepted.get("room_transition"))
    portal = _bit(accepted.get("portal_traversal"))
    if current is None or prior is None or transition is None or portal is None:
        return None
    return (
        current[0],
        current[1],
        prior[0],
        prior[1],
        transition,
        portal,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_room_resolution(
    conn: sqlite3.Connection,
    *,
    position_inside: object,
    room_id: object,
    prior_room_id: object = None,
    transition: object = False,
    transition_kind: object = "none",
    overlap: object = False,
    derived_from_geometry: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one resolution. The same rooms and transition do not write again."""
    accepted = check_room_resolution(
        position_inside=position_inside,
        room_id=room_id,
        prior_room_id=prior_room_id,
        transition=transition,
        transition_kind=transition_kind,
        overlap=overlap,
        derived_from_geometry=derived_from_geometry,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    key = _resolution_key(accepted)
    if key is None or not _quiet(accepted):
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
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
