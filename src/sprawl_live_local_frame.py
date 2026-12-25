"""Store one live local frame after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A frame is written only after check_local_frame accepts it.
This module does not copy those rules.
The row records the kind, the subject id, the subject, that one local unit is
one meter, that a renderer does not own the frame, and that the row is
readable.
The check returns the subject id, the subject, the meters bit, and the
renderer bit, so those stay on the row.
The meters bit is true. One local unit is one meter.
The renderer bit is false. A renderer does not own the frame.
The frame name and the unit stay off the row.
A global coordinate used for local placement stays off the row.
A renderer-owned frame stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the subject id and the subject.
The same subject id and subject do not write again.
A false flag does not change the row.
Repeating the local frame and the meter unit does not change the row.
Those bits are not the row.
A whitespace subject id is its own row.
A different subject id is another row.
A different subject is another row.
The subjects are room bounds, an avatar, an object, a portal anchor, a portal
shape, and a boundary attachment.
A different meters bit for that subject id and subject is history_rewrite and
leaves the row.
A different renderer bit for that subject id and subject is history_rewrite
and leaves the row.
A different readable bit for that subject id and subject is history_rewrite
and leaves the row.
A kind that is not local frame returns without a write.
A subject id that is missing, not a string, or empty is history_rewrite.
A subject that is missing, not a string, or not a member is history_rewrite.
A meters bit that is missing, not a bool, or not true is history_rewrite.
A renderer bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A frame on the result that is not local is history_rewrite.
A unit on the result that is not meter is history_rewrite.
A result that names a global coordinate, a renderer-owned frame, or a SOL hold
is history_rewrite.
A bad subject id, a bad subject, a bad frame, a bad unit, and a dishonest flag
stay off the row.
A global coordinate used for local placement, a renderer-owned frame, a SOL
hold, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not use a global coordinate for local placement.
It does not let a renderer own the frame.
It does not store a private key.
The claim is readable.
One local unit is one meter.
A renderer does not own the frame.
The six subjects are different rows.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_local_frame import (
    ObservationError,
    check_local_frame,
)

_TABLE = "live_local_frame"
_KIND = "local_frame"
_SUBJECTS = (
    "room_bounds",
    "avatar",
    "object",
    "portal_anchor",
    "portal_shape",
    "boundary_attachment",
)
_QUIET = (
    "stored",
    "readable",
)
_TEXT = {
    "frame": "local",
    "unit": "meter",
}
_CLOSED = (
    "global_for_local",
    "renderer_owned",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_local_frame (
    kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    subject TEXT NOT NULL,
    meters INTEGER NOT NULL,
    renderer INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, subject_id, subject)
)
"""

_INSERT = """
INSERT INTO live_local_frame (
    kind, subject_id, subject, meters, renderer, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, subject_id, subject, meters, renderer, readable
FROM live_local_frame
WHERE kind = ? AND subject_id = ? AND subject = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_local_frame table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_local_frame_no_update",
        """
        CREATE TRIGGER live_local_frame_no_update
        BEFORE UPDATE ON live_local_frame
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_local_frame_no_delete",
        """
        CREATE TRIGGER live_local_frame_no_delete
        BEFORE DELETE ON live_local_frame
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
    for name, required in _TEXT.items():
        if name in accepted and accepted[name] != required:
            raise ObservationError("history_rewrite")
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _frame_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    subject_id = accepted.get("subject_id")
    if type(subject_id) is not str or subject_id == "":
        raise ObservationError("history_rewrite")
    subject = accepted.get("subject")
    if type(subject) is not str or subject not in _SUBJECTS:
        raise ObservationError("history_rewrite")
    meters = _bool_bit(accepted, "meters")
    if meters is not True:
        raise ObservationError("history_rewrite")
    renderer = _bool_bit(accepted, "renderer")
    if renderer is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        subject_id,
        subject,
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
    return conn.execute(_READ, (key[0], key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_local_frame(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    subject: object,
    frame: object = "local",
    unit: object = "meter",
    global_for_local: object = False,
    renderer_owned: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one frame. The same subject id and subject do not write again."""
    accepted = check_local_frame(
        subject_id=subject_id,
        subject=subject,
        frame=frame,
        unit=unit,
        global_for_local=global_for_local,
        renderer_owned=renderer_owned,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _frame_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
