"""Store one live portal shape after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A shape is written only after check_portal_shape accepts it.
This module does not copy those rules.
The row records the kind, the portal, the shape, the visual, the traversal,
that the footprint is matched, and that the row is readable.
The check returns the portal, the shape, the visual, the traversal, and the
symmetric bit, so those stay on the row.
The symmetric bit is true. A matched footprint is the only shape admitted.
An asymmetric footprint stays off the row.
The visual is open or closed.
The traversal is activated or deactivated.
Open does not mean traversable.
An unplaced end stays deactivated.
Placement stays off the row.
The label stays off the row.
The default label is the destination room name, and that name stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the portal, the shape, the visual, and the traversal.
The same portal, shape, visual, and traversal do not write again.
A false flag does not change the row.
A matched symmetry does not change the row.
A destination-room label does not change the row.
Placing both ends does not change the row while the traversal stays.
Those bits are not the row.
A portal id that still has a non-space character is stored as given.
A different portal is another row.
A different shape is another row.
A different visual is another row.
A different traversal is another row.
The shapes are point, rectangle, box, circle, and cylinder.
A different symmetric bit for that portal, shape, visual, and traversal is
history_rewrite and leaves the row.
A different readable bit for that portal, shape, visual, and traversal is
history_rewrite and leaves the row.
A kind that is not portal shape returns without a write.
A portal that is missing, not a string, or blank is history_rewrite.
A shape that is missing, not a string, or not a member is history_rewrite.
A visual that is missing, not a string, or not a member is history_rewrite.
A traversal that is missing, not a string, or not a member is history_rewrite.
A symmetric bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a symmetry, a placement, a label, an open traversal, or a
SOL hold is history_rewrite.
A result that names a balance is history_rewrite when that balance is not false.
A bad portal, a bad shape, an asymmetric footprint, a bad visual, a bad
traversal, a bad label, an open traversal, an unplaced active end, and a
dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not place a portal.
It does not collect a fee.
It does not store placement.
It does not store the label.
It does not store a private key.
The claim is readable.
The footprint stays matched.
Open does not mean traversable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_portal_shape import (
    ObservationError,
    check_portal_shape,
)

_TABLE = "live_portal_shape"
_KIND = "portal_shape"
_SHAPES = (
    "point",
    "rectangle",
    "box",
    "circle",
    "cylinder",
)
_VISUALS = (
    "open",
    "closed",
)
_TRAVERSALS = (
    "activated",
    "deactivated",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "symmetry",
    "placed_source",
    "placed_dest",
    "label_mode",
    "open_means_traverse",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_portal_shape (
    kind TEXT NOT NULL,
    portal_id TEXT NOT NULL,
    shape TEXT NOT NULL,
    visual TEXT NOT NULL,
    traversal TEXT NOT NULL,
    symmetric INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, portal_id, shape, visual, traversal)
)
"""

_INSERT = """
INSERT INTO live_portal_shape (
    kind, portal_id, shape, visual, traversal, symmetric, readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, portal_id, shape, visual, traversal, symmetric, readable
FROM live_portal_shape
WHERE kind = ? AND portal_id = ? AND shape = ? AND visual = ?
  AND traversal = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_portal_shape table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_portal_shape_no_update",
        """
        CREATE TRIGGER live_portal_shape_no_update
        BEFORE UPDATE ON live_portal_shape
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_portal_shape_no_delete",
        """
        CREATE TRIGGER live_portal_shape_no_delete
        BEFORE DELETE ON live_portal_shape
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


def _portal(value: object) -> str:
    if type(value) is not str or value.strip() == "":
        raise ObservationError("history_rewrite")
    return value


def _member(value: object, allowed: tuple[str, ...]) -> str:
    if type(value) is not str or value not in allowed:
        raise ObservationError("history_rewrite")
    return value


def _shape_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    portal_id = _portal(accepted.get("portal_id"))
    shape = _member(accepted.get("shape"), _SHAPES)
    visual = _member(accepted.get("visual"), _VISUALS)
    traversal = _member(accepted.get("traversal"), _TRAVERSALS)
    symmetric = _bool_bit(accepted, "symmetric")
    if symmetric is not True:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        portal_id,
        shape,
        visual,
        traversal,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[0], key[1], key[2], key[3], key[4]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_portal_shape(
    conn: sqlite3.Connection,
    *,
    portal_id: object,
    shape: object,
    symmetry: object = "matched",
    visual: object = "closed",
    traversal: object = "deactivated",
    placed_source: object = False,
    placed_dest: object = False,
    label_mode: object = "destination_room",
    open_means_traverse: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one shape. The same portal, shape, visual, and traversal do not write again."""
    accepted = check_portal_shape(
        portal_id=portal_id,
        shape=shape,
        symmetry=symmetry,
        visual=visual,
        traversal=traversal,
        placed_source=placed_source,
        placed_dest=placed_dest,
        label_mode=label_mode,
        open_means_traverse=open_means_traverse,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _shape_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
