"""Store one live skeleton intent after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A skeleton intent is written only after check_skeleton_intent accepts it.
This module does not copy those rules.
The row records the kind, the shard, the informational bit, the allocates bit,
and that the row is readable.
The check returns the shard, the informational bit, and the allocates bit, so
those stay on the row.
The informational bit is true.
The intent is informational.
The allocates bit is false.
The intent does not allocate.
A quality tier stays off the row.
Creator notes stay off the row.
A parsed budget stays off the row.
An allocation stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard.
The same shard does not write again.
A different tier does not write again.
Different notes do not write again.
A false flag does not change the row.
Those bits are not the row.
A shard id of only spaces is stored as given.
An empty shard is not a row.
A different shard is another row.
A different informational bit for that shard is history_rewrite and leaves the
row.
A different allocates bit for that shard is history_rewrite and leaves the row.
A different readable bit for that shard is history_rewrite and leaves the row.
A kind that is not a skeleton intent returns without a write.
A shard that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
An informational bit that is missing, not a bool, or not true is
history_rewrite.
An allocates bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a quality tier, creator notes, a parsed budget, an
allocation, a balance, or a SOL hold is history_rewrite when that value is not
false.
A missing quality tier still records the row.
Missing notes still record the row.
A missing parsed budget still records the row.
A missing allocation still records the row.
A bad shard, a bad tier, bad notes, a parsed budget, an allocation, and a
dishonest flag stay off the row.
A string subclass shard passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not read a quality tier as a budget.
It does not store a quality tier.
It does not store creator notes.
It does not store a parsed budget.
It does not store an allocation.
It does not store a private key.
The claim is readable.
The intent is informational.
The intent does not allocate.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_intent import (
    ObservationError,
    check_skeleton_intent,
)

_TABLE = "live_skeleton_intent"
_KIND = "skeleton_intent"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "intended_quality_tier",
    "creator_notes",
    "parsed_for_budget",
    "allocates_resources",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_intent (
    kind TEXT NOT NULL,
    shard_id TEXT NOT NULL,
    informational INTEGER NOT NULL,
    allocates INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_id)
)
"""

_INSERT = """
INSERT INTO live_skeleton_intent (
    kind, shard_id, informational, allocates, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_id, informational, allocates, readable
FROM live_skeleton_intent
WHERE kind = ? AND shard_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_intent table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_intent_no_update",
        """
        CREATE TRIGGER live_skeleton_intent_no_update
        BEFORE UPDATE ON live_skeleton_intent
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_intent_no_delete",
        """
        CREATE TRIGGER live_skeleton_intent_no_delete
        BEFORE DELETE ON live_skeleton_intent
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


def _true_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not True:
        raise ObservationError("history_rewrite")
    return value


def _false_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not False:
        raise ObservationError("history_rewrite")
    return value


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _intent_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_id = _text(accepted.get("shard_id"))
    _true_bit(accepted, "informational")
    _false_bit(accepted, "allocates")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        shard_id,
        1,
        0,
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


def store_skeleton_intent(
    conn: sqlite3.Connection,
    *,
    shard_id: object,
    intended_quality_tier: object = "",
    creator_notes: object = "",
    parsed_for_budget: object = False,
    allocates_resources: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one skeleton intent. The same shard does not write again."""
    accepted = check_skeleton_intent(
        shard_id=shard_id,
        intended_quality_tier=intended_quality_tier,
        creator_notes=creator_notes,
        parsed_for_budget=parsed_for_budget,
        allocates_resources=allocates_resources,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _intent_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
