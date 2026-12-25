"""Store one live delta envelope after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A delta is written only after check_delta_envelope accepts it.
This module does not copy those rules.
The row records the event kind and whether the delta is authoritative.
The same kind and authority do not write again.
A different event kind or authority keeps its own row.
A different readable bit or applied bit on that row
is history_rewrite and leaves the row.
The object, the channel, the sequence, the changed values, and the
issued time stay off the row. The check requires them and does not
return them. Confidence and an out-of-order disposition stay off too.
A full snapshot is refused. A delta is not applied.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not apply the delta.
"""

from __future__ import annotations

import sqlite3

from sprawl_delta_envelope import ObservationError, check_delta_envelope

_TABLE = "live_delta_envelope"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "applied",
    "authoritative",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_delta_envelope (
    event_kind TEXT NOT NULL,
    authoritative INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    applied INTEGER NOT NULL,
    PRIMARY KEY (event_kind, authoritative)
)
"""

_INSERT = """
INSERT INTO live_delta_envelope (
    event_kind, authoritative, readable, applied
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT event_kind, authoritative, readable, applied
FROM live_delta_envelope
WHERE event_kind = ? AND authoritative = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_delta_envelope table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_delta_envelope_no_update",
        """
        CREATE TRIGGER live_delta_envelope_no_update
        BEFORE UPDATE ON live_delta_envelope
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_delta_envelope_no_delete",
        """
        CREATE TRIGGER live_delta_envelope_no_delete
        BEFORE DELETE ON live_delta_envelope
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


def _delta_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    event_kind = accepted.get("event_kind")
    authoritative = accepted.get("authoritative")
    readable = accepted.get("readable")
    applied = accepted.get("applied")
    if type(event_kind) is not str or event_kind == "":
        return None
    if (
        type(authoritative) is not bool
        or type(readable) is not bool
        or type(applied) is not bool
    ):
        return None
    return (
        event_kind,
        1 if authoritative else 0,
        1 if readable else 0,
        1 if applied else 0,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_delta_envelope(
    conn: sqlite3.Connection,
    *,
    channel: object,
    event_kind: object,
    sequence_id: object,
    changed: object,
    issued_at: object,
    authoritative: object,
    object_id: object = None,
    artifact_id: object = None,
    prior_sequence_id: object = None,
    full_snapshot: object = False,
    confidence: object = None,
    out_of_order: object = False,
    disposition: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one delta. The same kind and authority do not write again."""
    accepted = check_delta_envelope(
        object_id=object_id,
        artifact_id=artifact_id,
        channel=channel,
        event_kind=event_kind,
        sequence_id=sequence_id,
        prior_sequence_id=prior_sequence_id,
        changed=changed,
        full_snapshot=full_snapshot,
        issued_at=issued_at,
        authoritative=authoritative,
        confidence=confidence,
        out_of_order=out_of_order,
        disposition=disposition,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "delta_envelope" or not _quiet(accepted):
        return accepted
    key = _delta_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["applied"] is not False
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
