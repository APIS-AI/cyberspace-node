"""Store one live skeleton topology claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_skeleton_topology accepts it.
This module does not copy those rules.
The check returns only the accepted bit, so that stays on the row.
The check does not return a kind, a permitted bit, an overlap bit, a
blocking-boundary bit, an on-grid bit, an adjacency bit, a resolution bit,
a client-only bit, a readable bit, or a stored bit.
The row records the kind, the accepted bit, and that the row is readable.
The kind is skeleton_topology.
The accepted bit is true.
Sections 8.4 and 8.5 are the topology invariants and the access boundary.
A room does not overlap another room.
Growth stops at a blocking boundary.
Geometry stays on the node grid.
Adjacency is not traversability.
Current-room resolution stays determinate.
Room-building authority is permission-gated.
A click-to-place tool, a drag-to-grow tool, and a dimension-entry tool are
client ergonomics.
The core owns acceptance and rejection.
A client-only record is not that decision.
The seven inputs stay off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the kind.
There is one accepted row.
The same claim does not write again.
A different truth pattern the check still accepts does not write again.
Those inputs are not the row.
A different accepted bit for that claim is history_rewrite and leaves
the row.
A different readable bit for that claim is history_rewrite and leaves
the row.
A kind that is not skeleton topology returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton topology returns without
a write.
A kind that is a string subclass of skeleton topology is history_rewrite.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a permitted bit, an overlap bit, a blocking boundary,
an on-grid bit, an adjacency bit, a resolution bit, a client-only bit,
a balance, a SOL hold, an internal economy, or plugin object semantics is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of an input the check accepts still records the row.
The subclass does not stay on the row.
A string subclass of a closed flag on the result is history_rewrite.
The check refuses the first matching condition.
An unpermitted claim is permission_denied.
Overlap is overlap_rejected.
A blocking boundary is boundary_blocked.
Off the grid is grid_rejected.
Adjacency claimed traversable is adjacency_not_traversal.
An indeterminate resolution is resolution_ambiguous.
A client-only record is client_not_authority.
The check uses truth.
It does not require a bool.
A non-bool the check accepts is the same row.
A non-bool the check refuses writes nothing.
The store does not add a bool rule.
A refusal writes nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a claim is valid.
It does not edit geometry.
It does not store a permitted bit, an overlap bit, a blocking boundary,
an on-grid bit, an adjacency bit, a resolution bit, or a client-only bit.
It does not store a private key.
The claim is readable.
The accepted bit is the section 8.4 and 8.5 acceptance the check returned.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_topology import (
    ObservationError,
    check_skeleton_topology,
)

_TABLE = "live_skeleton_topology"
_KIND = "skeleton_topology"
_CLOSED = (
    "permitted",
    "overlap",
    "blocking_boundary",
    "on_grid",
    "adjacency_claimed_traversable",
    "resolution_determinate",
    "client_only",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_topology (
    kind TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_skeleton_topology (
    kind, accepted, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, accepted, readable
FROM live_skeleton_topology
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_topology table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_topology_no_update",
        """
        CREATE TRIGGER live_skeleton_topology_no_update
        BEFORE UPDATE ON live_skeleton_topology
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_topology_no_delete",
        """
        CREATE TRIGGER live_skeleton_topology_no_delete
        BEFORE DELETE ON live_skeleton_topology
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
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _topology_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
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
        (key[0],),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_skeleton_topology(
    conn: sqlite3.Connection,
    *,
    permitted: object,
    overlap: object,
    blocking_boundary: object,
    on_grid: object,
    adjacency_claimed_traversable: object,
    resolution_determinate: object,
    client_only: object,
) -> dict[str, object]:
    """Store one accepted claim. The same claim does not write again."""
    accepted = check_skeleton_topology(
        permitted=permitted,
        overlap=overlap,
        blocking_boundary=blocking_boundary,
        on_grid=on_grid,
        adjacency_claimed_traversable=adjacency_claimed_traversable,
        resolution_determinate=resolution_determinate,
        client_only=client_only,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _topology_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
