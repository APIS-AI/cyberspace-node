"""Store one live render boundary after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A boundary is written only after check_render_boundary accepts it.
This module does not copy those rules.
The row records that the protocol does not define a renderer.
The same reading does not write again.
A different readable bit on that row is history_rewrite and leaves the row.
The video, asset, weight, camera, and animation flags stay off the row.
The check requires them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not define a renderer.
"""

from __future__ import annotations

import sqlite3

from sprawl_ghost_boundary import ObservationError, check_render_boundary

_TABLE = "live_render_boundary"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "renderer_defined",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_render_boundary (
    renderer_defined INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (renderer_defined)
)
"""

_INSERT = """
INSERT INTO live_render_boundary (
    renderer_defined, readable
) VALUES (?, ?)
"""

_READ = """
SELECT renderer_defined, readable
FROM live_render_boundary
WHERE renderer_defined = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_render_boundary table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_render_boundary_no_update",
        """
        CREATE TRIGGER live_render_boundary_no_update
        BEFORE UPDATE ON live_render_boundary
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_render_boundary_no_delete",
        """
        CREATE TRIGGER live_render_boundary_no_delete
        BEFORE DELETE ON live_render_boundary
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


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _boundary_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    renderer_defined = accepted.get("renderer_defined")
    readable = accepted.get("readable")
    if type(renderer_defined) is not bool or type(readable) is not bool:
        return None
    return (
        1 if renderer_defined else 0,
        1 if readable else 0,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_render_boundary(
    conn: sqlite3.Connection,
    *,
    defines_video: object = False,
    defines_asset_format: object = False,
    defines_weights: object = False,
    defines_camera: object = False,
    defines_animation: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one boundary. The same reading does not write again."""
    accepted = check_render_boundary(
        defines_video=defines_video,
        defines_asset_format=defines_asset_format,
        defines_weights=defines_weights,
        defines_camera=defines_camera,
        defines_animation=defines_animation,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "render_boundary" or not _quiet(accepted):
        return accepted
    key = _boundary_key(accepted)
    if key is None:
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
