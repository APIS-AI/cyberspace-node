"""Store one live skeleton movement determinism claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_skeleton_determinism accepts it.
This module does not copy those rules.
The check returns the current room, the prior room, the transition, the kind,
and the accepted bit, so those stay on the row.
The check does not return a readable bit or a stored bit.
The kind on the row is the check's kind.
It is ordinary or portal.
It is not a store name.
The accepted bit is true.
Section 7.4 is movement determinism.
After an accepted move, the claim names the current room, the prior room,
whether a room transition occurred, and whether that transition was ordinary
movement or portal traversal.
A stay is ordinary, the transition is false, and the rooms are the same.
An ordinary change is ordinary, the transition is true, and the rooms differ.
A portal transition is portal and the transition is true.
A portal does not require the rooms to differ.
A room that is None is a room the check accepts.
The same room on a portal is a row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the kind, the current room, the prior room, and the transition.
The same claim does not write again.
A different room is another row.
A different kind is another row.
A different transition is another row.
A room of only spaces is a row when the check accepts it.
An empty room is not a row.
A case-different kind is not a row.
An empty kind is not a row.
A different accepted bit for that claim is history_rewrite and leaves the row.
A different readable bit for that claim is history_rewrite and leaves the row.
A returned kind that is missing, not a string, empty, a string subclass, or
not ordinary or portal is history_rewrite.
A string subclass is not a string.
A string subclass of ordinary or portal does not pass the check.
It is not a row.
A returned room that is missing, not a string, empty, or a string subclass
is history_rewrite.
A room that is None still records the row when the check accepts it.
A returned transition that is missing or not a bool is history_rewrite.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, an internal economy, or plugin
object semantics is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
An empty kind is kind_unknown.
A string subclass of a kind is kind_unknown.
A kind that is not ordinary or portal is kind_unknown.
A kind that is not a string is kind_unknown.
The check refuses it.
It is not a row.
A portal whose transition is not true is kind_mismatch.
An ordinary stay whose rooms differ is transition_mismatch.
An ordinary change whose rooms are the same is no_transition.
An empty room is room_missing.
A string subclass of a room is room_missing.
A room that is not a string and is not None is room_missing.
A bad kind, a mismatched kind, a missing transition, a mismatched transition,
and a missing room write nothing.
A transition the check returns that is not a bool writes nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that the rooms match the transition.
It does not move the participant.
It does not store a private key.
The claim is readable.
The kind is one section 7.4 transition kind.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_determinism import (
    ObservationError,
    check_skeleton_determinism,
)

_TABLE = "live_skeleton_determinism"
_KINDS = frozenset({"ordinary", "portal"})
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_determinism (
    kind TEXT NOT NULL,
    current_room TEXT,
    prior_room TEXT,
    transition INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, current_room, prior_room, transition)
)
"""

_INSERT = """
INSERT INTO live_skeleton_determinism (
    kind, current_room, prior_room, transition, accepted, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, current_room, prior_room, transition, accepted, readable
FROM live_skeleton_determinism
WHERE kind = ?
  AND current_room IS ?
  AND prior_room IS ?
  AND transition = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_determinism table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_determinism_no_update",
        """
        CREATE TRIGGER live_skeleton_determinism_no_update
        BEFORE UPDATE ON live_skeleton_determinism
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_determinism_no_delete",
        """
        CREATE TRIGGER live_skeleton_determinism_no_delete
        BEFORE DELETE ON live_skeleton_determinism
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


def _room(accepted: dict[str, object], name: str) -> object:
    if name not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[name]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _determinism_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" not in accepted:
        raise ObservationError("history_rewrite")
    kind = accepted["kind"]
    if type(kind) is not str or kind not in _KINDS:
        raise ObservationError("history_rewrite")
    transition = accepted.get("transition")
    if "transition" not in accepted or type(transition) is not bool:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        _room(accepted, "current_room"),
        _room(accepted, "prior_room"),
        1 if transition else 0,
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
        (key[0], key[1], key[2], key[3]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_skeleton_determinism(
    conn: sqlite3.Connection,
    *,
    current_room: object,
    prior_room: object,
    transition: object,
    kind: object,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_skeleton_determinism(
        current_room=current_room,
        prior_room=prior_room,
        transition=transition,
        kind=kind,
    )
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _determinism_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
