"""Live parcel occupancy on a caller-owned sqlite connection.

Seed, growth, and membership decisions are the checks in
sprawl_parcel_geometry. This module does not open a database file, does not
delete a parcel. The node runtime reaches this store through sprawl_live_records. The main parcel
row stays.
"""

from __future__ import annotations

import sqlite3

import sprawl_parcel_geometry as geometry


class LiveParcelError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def ensure_schema(connection: sqlite3.Connection) -> None:
    """Create live_parcel and live_parcel_cell if they are absent."""
    _connection(connection)
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS live_parcel (
            parcel_id TEXT PRIMARY KEY,
            is_main INTEGER NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS live_parcel_cell (
            parcel_id TEXT NOT NULL,
            x INTEGER NOT NULL,
            y INTEGER NOT NULL,
            z INTEGER NOT NULL,
            PRIMARY KEY (parcel_id, x, y, z)
        )
        """
    )


def seed_parcel(
    connection: sqlite3.Connection,
    *,
    parcel_id: str,
    cells: list,
    minimum_plot_size: int,
    max_extent_x: int,
    max_extent_y: int,
    max_extent_z: int,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Store one accepted seed. An overlapping seed writes nothing."""
    _connection(connection)
    accepted = geometry.check_parcel_seed(
        parcel_id=parcel_id,
        cells=cells,
        minimum_plot_size=minimum_plot_size,
        max_extent_x=max_extent_x,
        max_extent_y=max_extent_y,
        max_extent_z=max_extent_z,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    geometry.check_new_seed_against(
        cells=accepted["cells"],
        other_cells=_every_cell(connection),
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    parcel_key = accepted["parcel_id"]
    if _exists(connection, parcel_key):
        raise LiveParcelError("parcel_exists")
    is_main = not _has_main(connection)

    def apply() -> None:
        ensure_schema(connection)
        connection.execute(
            "INSERT INTO live_parcel (parcel_id, is_main) VALUES (?, ?)",
            (parcel_key, 1 if is_main else 0),
        )
        _insert_cells(connection, str(parcel_key), accepted["cells"])

    _write(connection, apply)
    stored = dict(accepted)
    stored["stored"] = True
    stored["is_main"] = is_main
    return stored


def grow_parcel(
    connection: sqlite3.Connection,
    *,
    parcel_id: str,
    added: list,
    blocking_walls: list,
    minimum_plot_size: int,
    max_extent_x: int,
    max_extent_y: int,
    max_extent_z: int,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Add occupied cells from one accepted growth. The parcel row stays."""
    _connection(connection)
    accepted = geometry.check_parcel_growth(
        parcel_id=parcel_id,
        cells=_owned(connection, parcel_id),
        added=added,
        other_cells=_other_cells(connection, parcel_id),
        blocking_walls=blocking_walls,
        minimum_plot_size=minimum_plot_size,
        max_extent_x=max_extent_x,
        max_extent_y=max_extent_y,
        max_extent_z=max_extent_z,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    parcel_key = str(accepted["parcel_id"])

    def apply() -> None:
        ensure_schema(connection)
        if not _exists(connection, parcel_key):
            raise LiveParcelError("parcel_missing")
        _insert_missing(connection, parcel_key, accepted["cells"])

    _write(connection, apply)
    stored = dict(accepted)
    stored["stored"] = True
    row = connection.execute(
        "SELECT is_main FROM live_parcel WHERE parcel_id = ?",
        (parcel_key,),
    ).fetchone()
    stored["is_main"] = row is not None and row[0] == 1
    return stored


def parcel_membership(
    connection: sqlite3.Connection,
    *,
    point: list,
    holds_sol: bool = False,
    writes_balance: bool = False,
    routes_sol: bool = False,
) -> dict[str, object]:
    """Resolve one point from the occupied cells already stored."""
    _connection(connection)
    return geometry.check_parcel_membership(
        point=point,
        parcels=_stored_parcels(connection),
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )


def _connection(connection: object) -> None:
    if type(connection) is not sqlite3.Connection:
        raise LiveParcelError("bad_connection")


def _ready(connection: sqlite3.Connection) -> bool:
    found = {
        str(row[0])
        for row in connection.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table'
              AND name IN ('live_parcel', 'live_parcel_cell')
            """
        )
    }
    return found == {"live_parcel", "live_parcel_cell"}


def _exists(connection: sqlite3.Connection, parcel_id: object) -> bool:
    if type(parcel_id) is not str or not _ready(connection):
        return False
    return (
        connection.execute(
            "SELECT 1 FROM live_parcel WHERE parcel_id = ?",
            (parcel_id,),
        ).fetchone()
        is not None
    )


def _has_main(connection: sqlite3.Connection) -> bool:
    if not _ready(connection):
        return False
    return (
        connection.execute(
            "SELECT 1 FROM live_parcel WHERE is_main = 1 LIMIT 1"
        ).fetchone()
        is not None
    )


def _owned(connection: sqlite3.Connection, parcel_id: object) -> list[list[int]]:
    if type(parcel_id) is not str or not _ready(connection):
        return []
    return _cells(connection, parcel_id)


def _other_cells(connection: sqlite3.Connection, parcel_id: object) -> list[list[int]]:
    if type(parcel_id) is not str or not _ready(connection):
        return []
    rows = connection.execute(
        """
        SELECT x, y, z FROM live_parcel_cell
        WHERE parcel_id != ?
        ORDER BY parcel_id, x, y, z
        """,
        (parcel_id,),
    ).fetchall()
    return _ints(rows)


def _every_cell(connection: sqlite3.Connection) -> list[list[int]]:
    if not _ready(connection):
        return []
    rows = connection.execute(
        """
        SELECT x, y, z FROM live_parcel_cell
        ORDER BY parcel_id, x, y, z
        """
    ).fetchall()
    return _ints(rows)


def _cells(connection: sqlite3.Connection, parcel_id: str) -> list[list[int]]:
    rows = connection.execute(
        """
        SELECT x, y, z FROM live_parcel_cell
        WHERE parcel_id = ?
        ORDER BY x, y, z
        """,
        (parcel_id,),
    ).fetchall()
    return _ints(rows)


def _ints(rows: list) -> list[list[int]]:
    return [[int(row[0]), int(row[1]), int(row[2])] for row in rows]


def _stored_parcels(connection: sqlite3.Connection) -> list[dict[str, object]]:
    if not _ready(connection):
        return []
    rows = connection.execute(
        "SELECT parcel_id FROM live_parcel ORDER BY parcel_id"
    ).fetchall()
    return [
        {"parcel_id": str(row[0]), "cells": _cells(connection, str(row[0]))}
        for row in rows
    ]


def _insert_cells(connection: sqlite3.Connection, parcel_id: str, cells: object) -> None:
    connection.executemany(
        "INSERT INTO live_parcel_cell (parcel_id, x, y, z) VALUES (?, ?, ?, ?)",
        [(parcel_id, cell[0], cell[1], cell[2]) for cell in cells],
    )


def _insert_missing(connection: sqlite3.Connection, parcel_id: str, cells: object) -> None:
    present = {
        (row[0], row[1], row[2])
        for row in connection.execute(
            "SELECT x, y, z FROM live_parcel_cell WHERE parcel_id = ?",
            (parcel_id,),
        )
    }
    missing = []
    for cell in cells:
        key = (cell[0], cell[1], cell[2])
        if key not in present:
            missing.append((parcel_id, key[0], key[1], key[2]))
    if missing:
        connection.executemany(
            "INSERT INTO live_parcel_cell (parcel_id, x, y, z) VALUES (?, ?, ?, ?)",
            missing,
        )


def _write(connection: sqlite3.Connection, apply) -> None:
    connection.execute("SAVEPOINT live_parcel_write")
    try:
        apply()
    except Exception:
        connection.execute("ROLLBACK TO live_parcel_write")
        connection.execute("RELEASE live_parcel_write")
        raise
    connection.execute("RELEASE live_parcel_write")
