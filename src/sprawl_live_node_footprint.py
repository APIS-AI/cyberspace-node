"""Store one live node footprint after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A footprint is written only after check_node_footprint accepts it.
This module does not copy those rules.
The row records the kind, the node, the grid, that the node exists unmapped,
whether it is on the map, and that the row is readable.
The check returns the node, the grid, the unmapped bit, and the mapped bit, so
those stay on the row.
The unmapped bit is true. The node exists when it is not on the map.
The mapped bit is the check's mapped bit. A map is not required.
The horizontal extent, the owned vertical extent, and the air extent stay off
the row.
A required map stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the node and the grid.
The same node and grid do not write again.
A false flag does not change the row.
Repeating the same extents does not change the row.
Those extents are not the row.
A whitespace node is its own row.
A whitespace grid is its own row.
A different node is another row.
A different grid is another row.
The APIS grid and another grid are different rows.
A mapped node and an unmapped node are different rows when the node or the
grid differs.
A different unmapped bit for that node and grid is history_rewrite and leaves
the row.
A different mapped bit for that node and grid is history_rewrite and leaves
the row.
A different readable bit for that node and grid is history_rewrite and leaves
the row.
A kind that is not node footprint returns without a write.
A node that is missing, not a string, or empty is history_rewrite.
A grid that is missing, not a string, or empty is history_rewrite.
An unmapped bit that is missing, not a bool, or not true is history_rewrite.
A mapped bit that is missing or not a bool is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a required map or a SOL hold is history_rewrite.
A bad node, a bad grid, a bad extent, an arbitrary footprint, and a dishonest
flag stay off the row.
A required map, a hold of SOL, a written balance, and a routed balance stay
off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not require a map.
It does not store an extent.
It does not store a private key.
The claim is readable.
The node exists when it is not on the map.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_node_footprint import (
    ObservationError,
    check_node_footprint,
)

_TABLE = "live_node_footprint"
_KIND = "node_footprint"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "map_required",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_node_footprint (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    grid_id TEXT NOT NULL,
    exists_unmapped INTEGER NOT NULL,
    mapped INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, node_id, grid_id)
)
"""

_INSERT = """
INSERT INTO live_node_footprint (
    kind, node_id, grid_id, exists_unmapped, mapped, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, node_id, grid_id, exists_unmapped, mapped, readable
FROM live_node_footprint
WHERE kind = ? AND node_id = ? AND grid_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_node_footprint table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_node_footprint_no_update",
        """
        CREATE TRIGGER live_node_footprint_no_update
        BEFORE UPDATE ON live_node_footprint
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_node_footprint_no_delete",
        """
        CREATE TRIGGER live_node_footprint_no_delete
        BEFORE DELETE ON live_node_footprint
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _footprint_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    node_id = accepted.get("node_id")
    if type(node_id) is not str or node_id == "":
        raise ObservationError("history_rewrite")
    grid_id = accepted.get("grid_id")
    if type(grid_id) is not str or grid_id == "":
        raise ObservationError("history_rewrite")
    exists_unmapped = _bool_bit(accepted, "exists_unmapped")
    if exists_unmapped is not True:
        raise ObservationError("history_rewrite")
    mapped = _bool_bit(accepted, "mapped")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        node_id,
        grid_id,
        1,
        1 if mapped else 0,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_node_footprint(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    grid_id: object,
    horizontal_m: object,
    owned_vertical_m: object,
    air_m: object,
    mapped: object = False,
    map_required: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one footprint. The same node and grid do not write again."""
    accepted = check_node_footprint(
        node_id=node_id,
        grid_id=grid_id,
        horizontal_m=horizontal_m,
        owned_vertical_m=owned_vertical_m,
        air_m=air_m,
        mapped=mapped,
        map_required=map_required,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _footprint_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
