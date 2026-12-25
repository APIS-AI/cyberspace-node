"""Store one live portal pair after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A portal pair is written only after check_portal_pair accepts it.
This module does not copy those rules.
The row records the portal id, the shape, the effective traversal,
and that nothing was charged.
Both ends share one matched shape.
The longer cooldown and the stricter capacity win.
An unplaced end is unpaired.
A fee is evaluated only while traversing and is not collected.
The same portal, shape, and effective traversal do not write again.
A different charged fact is history_rewrite and leaves the row.
A portal id that is not a str is not stored.
A shape that is not a str is not stored.
An effective traversal that is not a str is not stored.
A charged flag that is not a bool is not stored.
A charge is history_rewrite and writes nothing.
The cooldown, the capacity, the room names, and the labels stay off the row.
The table is append-only.
No lamport, balance, or fee column.
This module does not call Solana and does not route SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_portal_pair import PortalPairError, check_portal_pair

_TABLE = "live_portal_pair"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_portal_pair (
    portal_id TEXT NOT NULL,
    shape TEXT NOT NULL,
    effective_traversal TEXT NOT NULL,
    charged INTEGER NOT NULL,
    PRIMARY KEY (portal_id, shape, effective_traversal)
)
"""

_INSERT = """
INSERT INTO live_portal_pair (
    portal_id, shape, effective_traversal, charged
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT portal_id, shape, effective_traversal, charged
FROM live_portal_pair
WHERE portal_id = ? AND shape = ? AND effective_traversal = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_portal_pair table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_portal_pair_no_update",
        """
        CREATE TRIGGER live_portal_pair_no_update
        BEFORE UPDATE ON live_portal_pair
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_portal_pair_no_delete",
        """
        CREATE TRIGGER live_portal_pair_no_delete
        BEFORE DELETE ON live_portal_pair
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


def _text(value: object) -> str | None:
    if type(value) is str:
        return value
    return None


def _fetch(
    conn: sqlite3.Connection,
    portal_id: str,
    shape: str,
    effective_traversal: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (portal_id, shape, effective_traversal)).fetchone()


def _same(
    row: tuple[object, ...],
    portal_id: str,
    shape: str,
    effective_traversal: str,
    charged: int,
) -> bool:
    return (
        row[0] == portal_id
        and row[1] == shape
        and row[2] == effective_traversal
        and row[3] == charged
    )


def store_portal_pair(
    conn: sqlite3.Connection,
    *,
    portal_id: object,
    source_placed: object,
    destination_placed: object,
    source_room_name: object,
    destination_room_name: object,
    shape: object,
    visual_state: object,
    traversal_state: object,
    viewer_has_access: object,
    source_cooldown: object,
    destination_cooldown: object,
    source_capacity_mode: object,
    destination_capacity_mode: object,
    discoverability: object,
    source_node_id: object = None,
    destination_node_id: object = None,
    same_node_only: object = False,
    source_label: object = None,
    destination_label: object = None,
    symmetry_mode: object = "matched",
    source_capacity_limit: object = None,
    destination_capacity_limit: object = None,
    traversing: object = False,
    fee_due: object = False,
    paid: object = False,
    destination_available: object = True,
    fail_state: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one pair. The same portal, shape, and traversal do not write again."""
    accepted = check_portal_pair(
        portal_id=portal_id,  # type: ignore[arg-type]
        source_placed=source_placed,  # type: ignore[arg-type]
        destination_placed=destination_placed,  # type: ignore[arg-type]
        source_room_name=source_room_name,  # type: ignore[arg-type]
        destination_room_name=destination_room_name,  # type: ignore[arg-type]
        source_label=source_label,  # type: ignore[arg-type]
        destination_label=destination_label,  # type: ignore[arg-type]
        shape=shape,  # type: ignore[arg-type]
        symmetry_mode=symmetry_mode,  # type: ignore[arg-type]
        visual_state=visual_state,  # type: ignore[arg-type]
        traversal_state=traversal_state,  # type: ignore[arg-type]
        viewer_has_access=viewer_has_access,  # type: ignore[arg-type]
        source_cooldown=source_cooldown,  # type: ignore[arg-type]
        destination_cooldown=destination_cooldown,  # type: ignore[arg-type]
        source_capacity_mode=source_capacity_mode,  # type: ignore[arg-type]
        destination_capacity_mode=destination_capacity_mode,  # type: ignore[arg-type]
        source_capacity_limit=source_capacity_limit,  # type: ignore[arg-type]
        destination_capacity_limit=destination_capacity_limit,  # type: ignore[arg-type]
        traversing=traversing,  # type: ignore[arg-type]
        fee_due=fee_due,  # type: ignore[arg-type]
        paid=paid,  # type: ignore[arg-type]
        destination_available=destination_available,  # type: ignore[arg-type]
        fail_state=fail_state,  # type: ignore[arg-type]
        discoverability=discoverability,  # type: ignore[arg-type]
        source_node_id=source_node_id,  # type: ignore[arg-type]
        destination_node_id=destination_node_id,  # type: ignore[arg-type]
        same_node_only=same_node_only,  # type: ignore[arg-type]
        holds_sol=holds_sol,  # type: ignore[arg-type]
        writes_balance=writes_balance,  # type: ignore[arg-type]
        routes_sol=routes_sol,  # type: ignore[arg-type]
    )
    observed_id = _text(accepted["portal_id"])
    observed_shape = _text(accepted["shape"])
    observed_traversal = _text(accepted["effective_traversal"])
    charged = accepted["charged"]
    if (
        observed_id is None
        or observed_shape is None
        or observed_traversal is None
        or type(charged) is not bool
    ):
        return accepted
    if charged is not False or accepted["stored"] is not False:
        raise PortalPairError("history_rewrite")
    if (
        accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
    ):
        raise PortalPairError("history_rewrite")
    stored = _fetch(conn, observed_id, observed_shape, observed_traversal)
    if stored is not None:
        if _same(stored, observed_id, observed_shape, observed_traversal, 0):
            return accepted
        raise PortalPairError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, (observed_id, observed_shape, observed_traversal, 0))
    return accepted
