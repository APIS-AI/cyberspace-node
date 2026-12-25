"""Store one live move intent after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An intent is written only after check_move_intent accepts it.
This module does not copy those rules.
The row records the form and the three axes that form names.
A delta records dx, dy, and dz. An absolute intent records the target.
An int and a float stay distinct, so each axis is text.
The same intent does not write again.
A different form or a different axis keeps its own row.
A different accepted bit or position bit on that same row is history_rewrite
and leaves the row.
The other form's axes, the portal state, and the refusal flags stay off the row.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not move the participant.
"""

from __future__ import annotations

import sqlite3

from sprawl_move_intent import ObservationError, check_move_intent

_TABLE = "live_move_intent"
_FORMS = ("delta", "absolute")
_QUIET = (
    "accepted",
    "position_updated",
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_move_intent (
    form TEXT NOT NULL,
    axis_x_kind TEXT NOT NULL,
    axis_x_text TEXT NOT NULL,
    axis_y_kind TEXT NOT NULL,
    axis_y_text TEXT NOT NULL,
    axis_z_kind TEXT NOT NULL,
    axis_z_text TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    position_updated INTEGER NOT NULL,
    PRIMARY KEY (
        form,
        axis_x_kind, axis_x_text,
        axis_y_kind, axis_y_text,
        axis_z_kind, axis_z_text
    )
)
"""

_INSERT = """
INSERT INTO live_move_intent (
    form,
    axis_x_kind, axis_x_text,
    axis_y_kind, axis_y_text,
    axis_z_kind, axis_z_text,
    accepted, position_updated
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT form,
       axis_x_kind, axis_x_text,
       axis_y_kind, axis_y_text,
       axis_z_kind, axis_z_text,
       accepted, position_updated
FROM live_move_intent
WHERE form = ?
  AND axis_x_kind = ? AND axis_x_text = ?
  AND axis_y_kind = ? AND axis_y_text = ?
  AND axis_z_kind = ? AND axis_z_text = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_move_intent table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_move_intent_no_update",
        """
        CREATE TRIGGER live_move_intent_no_update
        BEFORE UPDATE ON live_move_intent
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_move_intent_no_delete",
        """
        CREATE TRIGGER live_move_intent_no_delete
        BEFORE DELETE ON live_move_intent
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


def _axis_key(value: object) -> tuple[str, str] | None:
    if type(value) is int:
        return ("int", str(value))
    if type(value) is float:
        return ("float", repr(value))
    return None


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _intent_key(
    accepted: dict[str, object],
    axes: tuple[object, object, object],
) -> tuple[object, ...] | None:
    if accepted.get("kind") != "move_intent":
        return None
    form = accepted.get("form")
    if type(form) is not str or form not in _FORMS:
        return None
    x_key = _axis_key(axes[0])
    y_key = _axis_key(axes[1])
    z_key = _axis_key(axes[2])
    if x_key is None or y_key is None or z_key is None:
        return None
    return (
        form,
        x_key[0],
        x_key[1],
        y_key[0],
        y_key[1],
        z_key[0],
        z_key[1],
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_move_intent(
    conn: sqlite3.Connection,
    *,
    form: object,
    dx: object = None,
    dy: object = None,
    dz: object = None,
    target_x: object = None,
    target_y: object = None,
    target_z: object = None,
    inside_node: object = True,
    blocked: object = False,
    boundary_allowed: object = True,
    portal_state: object = None,
    room_allowed: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one intent. The same form and axes do not write again."""
    accepted = check_move_intent(
        form=form,  # type: ignore[arg-type]
        dx=dx,
        dy=dy,
        dz=dz,
        target_x=target_x,
        target_y=target_y,
        target_z=target_z,
        inside_node=inside_node,  # type: ignore[arg-type]
        blocked=blocked,  # type: ignore[arg-type]
        boundary_allowed=boundary_allowed,  # type: ignore[arg-type]
        portal_state=portal_state,
        room_allowed=room_allowed,  # type: ignore[arg-type]
        holds_sol=holds_sol,  # type: ignore[arg-type]
        writes_balance=writes_balance,  # type: ignore[arg-type]
        routes_sol=routes_sol,  # type: ignore[arg-type]
    )
    if form == "delta":
        axes = (dx, dy, dz)
    elif form == "absolute":
        axes = (target_x, target_y, target_z)
    else:
        axes = (None, None, None)
    key = _intent_key(accepted, axes)
    if key is None or not _quiet(accepted):
        return accepted
    if (
        accepted["accepted"] is not True
        or accepted["position_updated"] is not True
        or accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["form"] != form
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
