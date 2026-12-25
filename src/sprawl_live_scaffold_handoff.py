"""Store one live scaffold handoff after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A handoff is written only after check_scaffold_handoff accepts it.
This module does not copy those rules.
The check returns kind scaffold_handoff, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold pose row.
The table is live_scaffold_handoff.
This is not live_scaffold_pose.
This store does not call that store.
This store does not call the stream wire store.
The pose row is not replaced.
The scaffold hands geometry and one stable primitive id, at the resolution
the viewport asked for.
A wireframe desk and a neural viewport both take that handoff.
The viewport may resample into its own grid.
resamples is true only when both grid sizes are set.
resamples stays on the row and is not the key.
A different resamples for the same ten is history_rewrite.
A fixed grid contract stays off the row as false.
A mask on the scaffold stays off the row as false.
A checkpoint that changes the scaffold stays off the row as false.
Rasterizing stays off the row as false.
A true one of those is history_rewrite.
A missing one still records as false.
Ids have to name every primitive.
An id width below the primitive count is history_rewrite.
The four sizes are integers.
The grid sizes are integers, or both null.
Uniqueness is node_id, viewport_id, primitive_id, asked_width, asked_height,
primitive_count, id_width, viewport, grid_width, and grid_height.
The same ten do not write again.
A missing kind still records as scaffold_handoff.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false
on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not rasterize.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_handoff import ObservationError, check_scaffold_handoff

_TABLE = "live_scaffold_handoff"
_KIND = "scaffold_handoff"
_COUNTS = ("asked_width", "asked_height", "primitive_count", "id_width")
_FIXED = (
    "fixes_grid",
    "mask_on_scaffold",
    "changes_scaffold",
    "rasterizes",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_handoff (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewport_id TEXT NOT NULL,
    primitive_id TEXT NOT NULL,
    asked_width INTEGER NOT NULL,
    asked_height INTEGER NOT NULL,
    primitive_count INTEGER NOT NULL,
    id_width INTEGER NOT NULL,
    viewport TEXT NOT NULL,
    grid_width INTEGER,
    grid_height INTEGER,
    resamples INTEGER NOT NULL,
    fixes_grid INTEGER NOT NULL,
    mask_on_scaffold INTEGER NOT NULL,
    changes_scaffold INTEGER NOT NULL,
    rasterizes INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_handoff (
    kind,
    node_id,
    viewport_id,
    primitive_id,
    asked_width,
    asked_height,
    primitive_count,
    id_width,
    viewport,
    grid_width,
    grid_height,
    resamples,
    fixes_grid,
    mask_on_scaffold,
    changes_scaffold,
    rasterizes,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewport_id,
    primitive_id,
    asked_width,
    asked_height,
    primitive_count,
    id_width,
    viewport,
    grid_width,
    grid_height,
    resamples,
    fixes_grid,
    mask_on_scaffold,
    changes_scaffold,
    rasterizes,
    accepted,
    readable
FROM live_scaffold_handoff
WHERE node_id = ?
  AND viewport_id = ?
  AND primitive_id = ?
  AND asked_width = ?
  AND asked_height = ?
  AND primitive_count = ?
  AND id_width = ?
  AND viewport = ?
  AND grid_width IS ?
  AND grid_height IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_handoff table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_handoff_no_update",
        """
        CREATE TRIGGER live_scaffold_handoff_no_update
        BEFORE UPDATE ON live_scaffold_handoff
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_handoff_no_delete",
        """
        CREATE TRIGGER live_scaffold_handoff_no_delete
        BEFORE DELETE ON live_scaffold_handoff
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


def _count(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not int or value <= 0:
        raise ObservationError("history_rewrite")
    return value


def _grids(accepted: dict[str, object]) -> tuple[int | None, int | None]:
    if "grid_width" not in accepted or "grid_height" not in accepted:
        raise ObservationError("history_rewrite")
    width = accepted["grid_width"]
    height = accepted["grid_height"]
    if width is None and height is None:
        return None, None
    if (
        type(width) is not int
        or type(height) is not int
        or width <= 0
        or height <= 0
    ):
        raise ObservationError("history_rewrite")
    return width, height


def _handoff_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewport_id = _plain(accepted, "viewport_id")
    primitive_id = _plain(accepted, "primitive_id")
    counts = tuple(_count(accepted, field) for field in _COUNTS)
    if counts[3] < counts[2]:
        raise ObservationError("history_rewrite")
    viewport = _plain(accepted, "viewport")
    grid_width, grid_height = _grids(accepted)
    if "resamples" not in accepted or type(accepted["resamples"]) is not bool:
        raise ObservationError("history_rewrite")
    resamples = grid_width is not None
    if accepted["resamples"] is not resamples:
        raise ObservationError("history_rewrite")
    fixed = tuple(_false_bit(accepted, field) for field in _FIXED)
    return (
        kind,
        node_id,
        viewport_id,
        primitive_id,
        *counts,
        viewport,
        grid_width,
        grid_height,
        1 if resamples else 0,
        *fixed,
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:11]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_handoff(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewport_id: object,
    primitive_id: object,
    asked_width: object,
    asked_height: object,
    primitive_count: object,
    id_width: object,
    viewport: object,
    grid_width: object = None,
    grid_height: object = None,
    fixes_grid: object = False,
    mask_on_scaffold: object = False,
    changes_scaffold: object = False,
    rasterizes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted handoff. The same ten do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_handoff(
        node_id=node_id,
        viewport_id=viewport_id,
        primitive_id=primitive_id,
        asked_width=asked_width,
        asked_height=asked_height,
        primitive_count=primitive_count,
        id_width=id_width,
        viewport=viewport,
        grid_width=grid_width,
        grid_height=grid_height,
        fixes_grid=fixes_grid,
        mask_on_scaffold=mask_on_scaffold,
        changes_scaffold=changes_scaffold,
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
    key = _handoff_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
