"""Store one live common envelope after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An envelope is written only after check_common_envelope accepts it.
This module does not copy those rules.
The row records that a proof is present.
The body stays off the row.
The same reading does not write again.
A different message, room, sender, kind, or target keeps its own row.
A different readable bit on that row is history_rewrite and leaves the row.
A missing proof on that row is history_rewrite and leaves the row.
The timestamp, the proof text, and the body stay off the row.
The check requires them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not interpret the body.
"""

from __future__ import annotations

import sqlite3

from sprawl_envelope_common import ObservationError, check_common_envelope

_TABLE = "live_common_envelope"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "proof_present",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_common_envelope (
    message_id TEXT NOT NULL,
    room_id TEXT NOT NULL,
    sender_participant_id TEXT NOT NULL,
    sender_identity_id TEXT NOT NULL,
    message_kind TEXT NOT NULL,
    target TEXT NOT NULL,
    proof_present INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        message_id,
        room_id,
        sender_participant_id,
        sender_identity_id,
        message_kind,
        target
    )
)
"""

_INSERT = """
INSERT INTO live_common_envelope (
    message_id, room_id, sender_participant_id, sender_identity_id,
    message_kind, target, proof_present, readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT message_id, room_id, sender_participant_id, sender_identity_id,
       message_kind, target, proof_present, readable
FROM live_common_envelope
WHERE message_id = ? AND room_id = ? AND sender_participant_id = ?
  AND sender_identity_id = ? AND message_kind = ? AND target = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_common_envelope table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_common_envelope_no_update",
        """
        CREATE TRIGGER live_common_envelope_no_update
        BEFORE UPDATE ON live_common_envelope
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_common_envelope_no_delete",
        """
        CREATE TRIGGER live_common_envelope_no_delete
        BEFORE DELETE ON live_common_envelope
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


def _envelope_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    message_id = accepted.get("message_id")
    room_id = accepted.get("room_id")
    sender_participant_id = accepted.get("sender_participant_id")
    sender_identity_id = accepted.get("sender_identity_id")
    message_kind = accepted.get("message_kind")
    target = accepted.get("target")
    proof_present = accepted.get("proof_present")
    readable = accepted.get("readable")
    texts = (
        message_id,
        room_id,
        sender_participant_id,
        sender_identity_id,
        message_kind,
        target,
    )
    for text in texts:
        if type(text) is not str or text == "":
            return None
    if type(proof_present) is not bool or type(readable) is not bool:
        return None
    return (
        message_id,
        room_id,
        sender_participant_id,
        sender_identity_id,
        message_kind,
        target,
        1 if proof_present else 0,
        1 if readable else 0,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[:6]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_common_envelope(
    conn: sqlite3.Connection,
    *,
    message_id: object = None,
    room_id: object = None,
    sender_participant_id: object = None,
    sender_identity_id: object = None,
    message_kind: object = None,
    target: object = None,
    timestamp: object = None,
    auth_proof: object = None,
    body: object = None,
    artifact_links: object = None,
    client_context_ref: object = None,
    metadata: object = None,
    sequence_id: object = None,
    prior_sequence_id: object = None,
    base_state_ref: object = None,
    authoritative: object = None,
    confidence: object = None,
    stale_after: object = None,
    fault_after: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one envelope. The same reading does not write again."""
    accepted = check_common_envelope(
        message_id=message_id,
        room_id=room_id,
        sender_participant_id=sender_participant_id,
        sender_identity_id=sender_identity_id,
        message_kind=message_kind,
        target=target,
        timestamp=timestamp,
        auth_proof=auth_proof,
        body=body,
        artifact_links=artifact_links,
        client_context_ref=client_context_ref,
        metadata=metadata,
        sequence_id=sequence_id,
        prior_sequence_id=prior_sequence_id,
        base_state_ref=base_state_ref,
        authoritative=authoritative,
        confidence=confidence,
        stale_after=stale_after,
        fault_after=fault_after,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "envelope" or not _quiet(accepted):
        return accepted
    key = _envelope_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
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
