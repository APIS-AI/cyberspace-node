"""Store one live room envelope after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A room envelope is written only after check_room_envelope accepts it.
This module does not copy those rules.
The row records the target, that the envelope is public, and that a proof
is present.
The body, the display name, the proof text, the message, the room, and the
senders stay off the row.
The same target does not write again.
A different target keeps its own row.
A different public bit, proof bit, or readable bit on that row
is history_rewrite and leaves the row.
A direct target is not public.
A missing field, a missing body, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not print the proof text or the body.
"""

from __future__ import annotations

import sqlite3

from sprawl_room_envelope import ObservationError, check_room_envelope

_TABLE = "live_room_envelope"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "public",
    "proof_present",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_room_envelope (
    target TEXT NOT NULL,
    public INTEGER NOT NULL,
    proof_present INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (target)
)
"""

_INSERT = """
INSERT INTO live_room_envelope (
    target, public, proof_present, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT target, public, proof_present, readable
FROM live_room_envelope
WHERE target = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_room_envelope table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_room_envelope_no_update",
        """
        CREATE TRIGGER live_room_envelope_no_update
        BEFORE UPDATE ON live_room_envelope
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_room_envelope_no_delete",
        """
        CREATE TRIGGER live_room_envelope_no_delete
        BEFORE DELETE ON live_room_envelope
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


def _room_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    target = accepted.get("target")
    if type(target) is not str or target == "":
        return None
    flags = []
    for name in ("public", "proof_present", "readable"):
        value = accepted.get(name)
        if type(value) is not bool:
            return None
        flags.append(1 if value else 0)
    return (target, *flags)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_room_envelope(
    conn: sqlite3.Connection,
    *,
    message_id: object = None,
    room_id: object = None,
    sender_participant_id: object = None,
    sender_identity_id: object = None,
    sender_display_name: object = None,
    message_kind: object = None,
    auth_proof: object = None,
    timestamp: object = None,
    body: object = None,
    target: object = None,
    artifact_links: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one room envelope. The same target does not write again."""
    accepted = check_room_envelope(
        message_id=message_id,
        room_id=room_id,
        sender_participant_id=sender_participant_id,
        sender_identity_id=sender_identity_id,
        sender_display_name=sender_display_name,
        message_kind=message_kind,
        auth_proof=auth_proof,
        timestamp=timestamp,
        body=body,
        target=target,
        artifact_links=artifact_links,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "room_envelope" or not _quiet(accepted):
        return accepted
    key = _room_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["public"] is not True
        or accepted["proof_present"] is not True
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
