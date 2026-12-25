"""Store one live skeleton goal concern after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A concern is written only after check_skeleton_goal accepts it.
This module does not copy those rules.
The check returns the concern and the accepted bit, so those stay on the row.
The check does not return a kind, a readable bit, or a stored bit.
The row records the kind, the concern, the accepted bit, and that the row
is readable.
The kind is skeleton_goal.
The accepted bit is true.
Section 1 is the goal.
The concern is movement, room-building, a portal edge, or skeleton scene
state.
Section 2 is the constraint.
Decorative rendering, crafting, an item catalog, scaffold automation,
heavy physics, combat, an internal economy, and plugin-specific object
semantics are not core.
A SOL payment is not this function.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the concern.
The same concern does not write again.
Those values are not the row.
The four concerns are movement, room_building, portal_edge, and
skeleton_scene.
A different concern is another row.
A concern of only spaces is not a row.
A case-different concern is not a row.
An empty concern is not a row.
A different accepted bit for that concern is history_rewrite and leaves
the row.
A different readable bit for that concern is history_rewrite and leaves
the row.
A kind that is not skeleton goal returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton goal returns without a
write.
A kind that is a string subclass of skeleton goal is history_rewrite.
A returned concern that is missing, not a string, empty, a string
subclass, or not one of the four is history_rewrite.
A string subclass is not a string.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, an internal economy, or
plugin object semantics is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
An empty concern is concern_missing.
A concern that is not a string is concern_missing.
A string subclass is concern_missing.
The check refuses it.
It is not a row.
A not-core concern is not_core.
An unknown concern is concern_unknown.
A bad concern, a missing concern, a not-core concern, and an unknown
concern write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a concern is core.
It does not store a private key.
The claim is readable.
The concern is one section 1 core concern.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_goal import (
    ObservationError,
    check_skeleton_goal,
)

_TABLE = "live_skeleton_goal"
_KIND = "skeleton_goal"
_CORE = frozenset(
    {
        "movement",
        "room_building",
        "portal_edge",
        "skeleton_scene",
    }
)
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_goal (
    kind TEXT NOT NULL,
    concern TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, concern)
)
"""

_INSERT = """
INSERT INTO live_skeleton_goal (
    kind, concern, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, concern, accepted, readable
FROM live_skeleton_goal
WHERE kind = ? AND concern = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_goal table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_goal_no_update",
        """
        CREATE TRIGGER live_skeleton_goal_no_update
        BEFORE UPDATE ON live_skeleton_goal
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_goal_no_delete",
        """
        CREATE TRIGGER live_skeleton_goal_no_delete
        BEFORE DELETE ON live_skeleton_goal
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


def _goal_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    concern = accepted.get("concern")
    if type(concern) is not str or concern not in _CORE:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        concern,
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


def store_skeleton_goal(
    conn: sqlite3.Connection,
    *,
    concern: object,
) -> dict[str, object]:
    """Store one core concern. The same concern does not write again."""
    accepted = check_skeleton_goal(concern=concern)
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
    key = _goal_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
