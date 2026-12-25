"""Store one live portal traversal after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A traversal is written only after check_portal_traversal accepts it.
This module does not copy those rules.
The row records the two portal parts, the destination room and anchor,
and the two nodes when the pair names them.
A missing node pair is not a cross-node landing.
Cooldown and capacity each keep their own row.
The same traversal does not write again.
A different room, portal, node, cooldown, or capacity keeps its own row.
A different cross-node bit or landing on that same row is history_rewrite
and leaves the row.
Adjacency, activation, access, a blocked destination, a same-node rule,
and a collected fee stay off the row.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not traverse the portal.
"""

from __future__ import annotations

import sqlite3

from sprawl_portal_traversal import ObservationError, check_portal_traversal

_TABLE = "live_portal_traversal"
_QUIET = ("stored", "holds_sol", "writes_balance", "routes_sol")
_LANDING = "destination_portal"

_CREATE = """
CREATE TABLE IF NOT EXISTS live_portal_traversal (
    destination_room_id TEXT NOT NULL,
    destination_anchor TEXT NOT NULL,
    source_portal_id TEXT NOT NULL,
    destination_portal_id TEXT NOT NULL,
    source_open INTEGER NOT NULL,
    source_node_id TEXT NOT NULL,
    destination_open INTEGER NOT NULL,
    destination_node_id TEXT NOT NULL,
    cooldown_applied INTEGER NOT NULL,
    capacity_applied INTEGER NOT NULL,
    cross_node INTEGER NOT NULL,
    landing TEXT NOT NULL,
    PRIMARY KEY (
        destination_room_id, destination_anchor,
        source_portal_id, destination_portal_id,
        source_open, source_node_id,
        destination_open, destination_node_id,
        cooldown_applied, capacity_applied
    )
)
"""

_INSERT = """
INSERT INTO live_portal_traversal (
    destination_room_id, destination_anchor,
    source_portal_id, destination_portal_id,
    source_open, source_node_id,
    destination_open, destination_node_id,
    cooldown_applied, capacity_applied,
    cross_node, landing
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT destination_room_id, destination_anchor,
       source_portal_id, destination_portal_id,
       source_open, source_node_id,
       destination_open, destination_node_id,
       cooldown_applied, capacity_applied,
       cross_node, landing
FROM live_portal_traversal
WHERE destination_room_id = ? AND destination_anchor = ?
  AND source_portal_id = ? AND destination_portal_id = ?
  AND source_open = ? AND source_node_id = ?
  AND destination_open = ? AND destination_node_id = ?
  AND cooldown_applied = ? AND capacity_applied = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_portal_traversal table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_portal_traversal_no_update",
        """
        CREATE TRIGGER live_portal_traversal_no_update
        BEFORE UPDATE ON live_portal_traversal
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_portal_traversal_no_delete",
        """
        CREATE TRIGGER live_portal_traversal_no_delete
        BEFORE DELETE ON live_portal_traversal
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
    if type(value) is str and value != "":
        return value
    return None


def _node_key(value: object) -> tuple[int, str] | None:
    if value is None:
        return (1, "")
    if type(value) is str and value != "":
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


def _traversal_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    if accepted.get("kind") != "portal_traversal":
        return None
    room = _text(accepted.get("destination_room_id"))
    anchor = _text(accepted.get("destination_anchor"))
    source = _text(accepted.get("source_portal_id"))
    destination = _text(accepted.get("destination_portal_id"))
    source_node = _node_key(accepted.get("source_node_id"))
    destination_node = _node_key(accepted.get("destination_node_id"))
    cooldown = _bit(accepted.get("cooldown_applied"))
    capacity = _bit(accepted.get("capacity_applied"))
    cross = _bit(accepted.get("cross_node"))
    landing = accepted.get("landing")
    if (
        room is None
        or anchor is None
        or source is None
        or destination is None
        or source_node is None
        or destination_node is None
        or cooldown is None
        or capacity is None
        or cross is None
        or type(landing) is not str
    ):
        return None
    return (
        room,
        anchor,
        source,
        destination,
        source_node[0],
        source_node[1],
        destination_node[0],
        destination_node[1],
        cooldown,
        capacity,
        cross,
        landing,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[:10]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_portal_traversal(
    conn: sqlite3.Connection,
    *,
    both_ends_placed: object,
    activation_state: object,
    access_allowed: object,
    destination_blocked: object,
    destination_room_id: object,
    destination_anchor: object,
    source_portal_id: object,
    destination_portal_id: object,
    source_node_id: object = None,
    destination_node_id: object = None,
    landing: object = _LANDING,
    same_node_only: object = False,
    adjacency_only: object = False,
    cooldown_applied: object = False,
    capacity_applied: object = False,
    fee_collected: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one traversal. The same landing does not write again."""
    accepted = check_portal_traversal(
        both_ends_placed=both_ends_placed,
        activation_state=activation_state,
        access_allowed=access_allowed,
        destination_blocked=destination_blocked,
        destination_room_id=destination_room_id,
        destination_anchor=destination_anchor,
        source_portal_id=source_portal_id,
        destination_portal_id=destination_portal_id,
        source_node_id=source_node_id,
        destination_node_id=destination_node_id,
        landing=landing,
        same_node_only=same_node_only,
        adjacency_only=adjacency_only,
        cooldown_applied=cooldown_applied,
        capacity_applied=capacity_applied,
        fee_collected=fee_collected,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    key = _traversal_key(accepted)
    if key is None or not _quiet(accepted):
        return accepted
    collected = accepted.get("fee_collected")
    if type(collected) is not bool:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or collected is not False
        or accepted["landing"] != _LANDING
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
