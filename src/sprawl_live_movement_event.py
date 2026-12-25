"""Store one live movement event after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An event is written only after check_movement_event accepts it.
This module does not copy those rules.
The row records the event kind and, when the card is a rejection, the reason.
A position change, a room transition, a portal traversal, and a rejection
each keep their own row.
A different rejection reason keeps its own row.
The same kind and reason do not write again.
A different emitted bit or compact bit on that same row is history_rewrite
and leaves the row.
A reason the card does not carry stays off the row.
The snapshot flag stays off the row.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana and does not route SOL.
It does not emit the event.
"""

from __future__ import annotations

import sqlite3

from sprawl_movement_event import ObservationError, check_movement_event

_TABLE = "live_movement_event"
_KINDS = frozenset(
    {
        "position_changed",
        "room_transition",
        "portal_traversal",
        "move_rejected",
    }
)
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "emitted",
    "compact",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_movement_event (
    event_kind TEXT NOT NULL,
    reason TEXT NOT NULL,
    emitted INTEGER NOT NULL,
    compact INTEGER NOT NULL,
    PRIMARY KEY (event_kind, reason)
)
"""

_INSERT = """
INSERT INTO live_movement_event (
    event_kind, reason, emitted, compact
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT event_kind, reason, emitted, compact
FROM live_movement_event
WHERE event_kind = ? AND reason = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_movement_event table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_movement_event_no_update",
        """
        CREATE TRIGGER live_movement_event_no_update
        BEFORE UPDATE ON live_movement_event
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_movement_event_no_delete",
        """
        CREATE TRIGGER live_movement_event_no_delete
        BEFORE DELETE ON live_movement_event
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


def _reason_text(accepted: dict[str, object]) -> str | None:
    kind = accepted.get("event_kind")
    if type(kind) is not str or kind not in _KINDS:
        return None
    if kind == "move_rejected":
        reason = accepted.get("reason")
        if type(reason) is not str or reason == "":
            return None
        return reason
    if "reason" in accepted:
        return None
    return ""


def _fetch(
    conn: sqlite3.Connection,
    event_kind: str,
    reason: str,
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (event_kind, reason)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_movement_event(
    conn: sqlite3.Connection,
    *,
    event_kind: object,
    reason: object = None,
    compact: object = True,
    snapshot: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one event card. The same kind and reason do not write again."""
    accepted = check_movement_event(
        event_kind=event_kind,
        reason=reason,
        compact=compact,
        snapshot=snapshot,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "movement_event" or not _quiet(accepted):
        return accepted
    reason_text = _reason_text(accepted)
    if reason_text is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["emitted"] is not True
        or accepted["compact"] is not True
    ):
        raise ObservationError("history_rewrite")
    kind = accepted["event_kind"]
    key = (kind, reason_text, 1, 1)
    stored = _fetch(conn, kind, reason_text)  # type: ignore[arg-type]
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
