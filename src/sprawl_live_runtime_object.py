"""Store one live runtime object claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_object accepts it.
This module does not copy those rules.
The check returns the accepted bit, the subject, and interpreted false.
It does not return stored.
A missing stored bit still records the row.
The row does not have a stored column.
The check does not return a kind or a readable bit.
Those stay off the returned dict.
The row records the kind, the subject, the interpreted bit, the accepted
bit, and that the row is readable.
The kind on the row is runtime_object.
The accepted bit is true.
The interpreted bit on the row is false.
Section 3 Objects and Positions is the runtime object claim.
Objects are opaque state carriers.
The runtime may store object state and does not interpret its meaning.
Participant and object positions are generic coordinates only.
Movement semantics, physics, and rendering are outside the core runtime.
Accepted subjects are object and position.
Those two subjects are two rows.
Uniqueness is the subject.
The same subject does not write again.
interpreted stays false on both rows.
An empty subject or a subject that is not a string is subject_missing.
That is checked first.
A string subclass of an empty subject is subject_missing.
A bit that is not exactly True and not exactly False is dishonest_claim.
The order of the bits is interprets_state, then applies_physics, then
renders.
A subject that is not object or position is subject_unknown.
interprets_state true is state_opaque.
applies_physics true is physics_outside.
renders true is rendering_outside.
Those are not rows.
The order is subject_missing, then dishonest_claim for interprets_state,
then dishonest_claim for applies_physics, then dishonest_claim for
renders, then subject_unknown, then state_opaque, then physics_outside,
then rendering_outside.
A bad interprets_state is dishonest_claim even when the subject is
unknown and even when physics or rendering is bad.
A bad physics bit is dishonest_claim even when the subject is unknown and
even when rendering is bad.
An unknown subject with interprets_state false is subject_unknown, not
state_opaque.
An object that interprets state is state_opaque, not physics_outside,
even when physics is also true.
An object that applies physics and does not interpret state is
physics_outside, not rendering_outside, even when it also renders.
The check uses isinstance on the subject.
A string subclass is a string for the check.
A string subclass of object or position passes the check, and the
returned subject is that subclass.
A returned subject that is a string subclass is history_rewrite.
It is not a row.
The store does not add a stricter input rule.
A string subclass of an unknown subject is subject_unknown.
The check returns the subject it was given and interpreted false.
A returned subject that is missing, not a string, empty, a string
subclass, or not object or position is history_rewrite.
A returned interpreted bit that is missing, not a bool, a bool subclass,
or not false is history_rewrite.
A kind that is not runtime object returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime object returns without a
write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime object is history_rewrite.
A plain kind of runtime object on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is not a bool returns without a write.
A different accepted bit for that subject is history_rewrite and leaves
the row.
A different readable bit for that subject is history_rewrite and leaves
the row.
A different interpreted bit for that subject is history_rewrite and
leaves the row.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
interprets_state, applies_physics, and renders on the result stay off
the row.
A missing subject, a dishonest claim, an unknown subject, interpreted
state, physics, and rendering write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store an object or a position.
It does not store a private key.
The claim is readable.
The subject is one section 3 object subject.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_object import (
    ObservationError,
    check_runtime_object,
)

_TABLE = "live_runtime_object"
_KIND = "runtime_object"
_SUBJECTS = frozenset({"object", "position"})
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_runtime_object (
    kind TEXT NOT NULL,
    subject TEXT NOT NULL,
    interpreted INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, subject)
)
"""

_INSERT = """
INSERT INTO live_runtime_object (
    kind, subject, interpreted, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, subject, interpreted, accepted, readable
FROM live_runtime_object
WHERE kind = ? AND subject = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_object table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_object_no_update",
        """
        CREATE TRIGGER live_runtime_object_no_update
        BEFORE UPDATE ON live_runtime_object
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_object_no_delete",
        """
        CREATE TRIGGER live_runtime_object_no_delete
        BEFORE DELETE ON live_runtime_object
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


def _object_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    subject = accepted.get("subject")
    if type(subject) is not str or subject not in _SUBJECTS:
        raise ObservationError("history_rewrite")
    interpreted = accepted.get("interpreted")
    if type(interpreted) is not bool or interpreted is not False:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        subject,
        0,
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


def store_runtime_object(
    conn: sqlite3.Connection,
    *,
    subject: object,
    interprets_state: object,
    applies_physics: object,
    renders: object,
) -> dict[str, object]:
    """Store one accepted object subject. The same subject does not write again."""
    accepted = check_runtime_object(
        subject=subject,
        interprets_state=interprets_state,
        applies_physics=applies_physics,
        renders=renders,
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
    key = _object_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
