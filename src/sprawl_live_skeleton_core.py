"""Store one live skeleton core truth after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A truth is written only after check_skeleton_core accepts it.
This module does not copy those rules.
The check returns the truth and the accepted bit, so those stay on the row.
The check does not return a kind, a readable bit, or a stored bit.
The row records the kind, the truth, the accepted bit, and that the row
is readable.
The kind is skeleton_core.
The accepted bit is true.
The truth is one owned world truth.
A portal is traversal truth.
It is not plugin-defined movement.
An internal economy is refused.
A balance is refused.
The qualities are deterministic, agent-legible, bounded, permission-safe,
and low-noise.
Every quality has to hold.
Those qualities stay off the row.
The check treats a truthy quality as present.
A truthy quality that is not a bool still records the row.
This store does not add a dishonest_claim rule the check does not have.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the truth.
The same truth does not write again.
An explicit true quality does not write again.
Those values are not the row.
The eleven truths are absolute_position, room_resolution,
movement_decision, room_geometry, boundary_traversal, overlap_rejection,
portal_placement, portal_traversal, scene_envelope, scene_inspection,
and topology_event.
A different truth is another row.
A truth of only spaces is not a row.
A case-different truth is not a row.
An empty truth is not a row.
A different accepted bit for that truth is history_rewrite and leaves
the row.
A different readable bit for that truth is history_rewrite and leaves
the row.
A kind that is not skeleton core returns without a write.
A missing kind still records the row.
A truth that is missing, not a string, empty, or not one of the eleven
is history_rewrite.
A string subclass is not a string.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a quality records the row when that value is True.
A quality on the result that is false or not a bool is history_rewrite.
A result that names a balance, a SOL hold, an internal economy, or
plugin movement is history_rewrite when that value is not false.
A missing quality still records the row.
A bad truth, a missing truth, an internal economy, a balance, plugin
movement, and a false quality write nothing.
A string subclass of an owned truth passes the check and is
history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a truth is owned.
It does not store a quality.
It does not store a private key.
The claim is readable.
The truth is one owned world truth.
The core is deterministic, agent-legible, bounded, permission-safe,
and low-noise.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_core import (
    ObservationError,
    check_skeleton_core,
)

_TABLE = "live_skeleton_core"
_KIND = "skeleton_core"
_OWNED_TRUTHS = frozenset(
    {
        "absolute_position",
        "room_resolution",
        "movement_decision",
        "room_geometry",
        "boundary_traversal",
        "overlap_rejection",
        "portal_placement",
        "portal_traversal",
        "scene_envelope",
        "scene_inspection",
        "topology_event",
    }
)
_QUALITIES = (
    "deterministic",
    "agent_legible",
    "bounded",
    "permission_safe",
    "low_noise",
)
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_movement",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_core (
    kind TEXT NOT NULL,
    truth TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, truth)
)
"""

_INSERT = """
INSERT INTO live_skeleton_core (
    kind, truth, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, truth, accepted, readable
FROM live_skeleton_core
WHERE kind = ? AND truth = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_core table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_core_no_update",
        """
        CREATE TRIGGER live_skeleton_core_no_update
        BEFORE UPDATE ON live_skeleton_core
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_core_no_delete",
        """
        CREATE TRIGGER live_skeleton_core_no_delete
        BEFORE DELETE ON live_skeleton_core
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


def _qualities(accepted: dict[str, object]) -> None:
    for name in _QUALITIES:
        if name not in accepted:
            continue
        value = accepted[name]
        if type(value) is not bool or value is not True:
            raise ObservationError("history_rewrite")


def _core_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    truth = accepted.get("truth")
    if type(truth) is not str or truth not in _OWNED_TRUTHS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        truth,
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
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_skeleton_core(
    conn: sqlite3.Connection,
    *,
    truth: object,
    deterministic: object = True,
    agent_legible: object = True,
    bounded: object = True,
    permission_safe: object = True,
    low_noise: object = True,
) -> dict[str, object]:
    """Store one owned truth. The same truth does not write again."""
    accepted = check_skeleton_core(
        truth=truth,
        deterministic=deterministic,
        agent_legible=agent_legible,
        bounded=bounded,
        permission_safe=permission_safe,
        low_noise=low_noise,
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
    _qualities(accepted)
    key = _core_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
