"""Store one live direct envelope after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A direct envelope is written only after check_direct_envelope accepts it.
This module does not copy those rules.
The row records the recipient, that a proof is present, and whether
metadata may be kept.
The body, the proof text, the delivery metadata, the message, the room,
and the senders stay off the row.
The same recipient does not write again.
A different recipient keeps its own row.
A different proof bit, metadata bit, or readable bit on that row
is history_rewrite and leaves the row.
Persisting the body is refused.
A missing field, a bad field, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not print the proof text or the body.
"""

from __future__ import annotations

import sqlite3

from sprawl_direct_envelope import ObservationError, check_direct_envelope

_TABLE = "live_direct_envelope"
_QUIET = (
    "stored",
    "body_stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "proof_present",
    "metadata_allowed",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_direct_envelope (
    recipient_participant_id TEXT NOT NULL,
    proof_present INTEGER NOT NULL,
    metadata_allowed INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (recipient_participant_id)
)
"""

_INSERT = """
INSERT INTO live_direct_envelope (
    recipient_participant_id, proof_present, metadata_allowed, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT recipient_participant_id, proof_present, metadata_allowed, readable
FROM live_direct_envelope
WHERE recipient_participant_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_direct_envelope table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_direct_envelope_no_update",
        """
        CREATE TRIGGER live_direct_envelope_no_update
        BEFORE UPDATE ON live_direct_envelope
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_direct_envelope_no_delete",
        """
        CREATE TRIGGER live_direct_envelope_no_delete
        BEFORE DELETE ON live_direct_envelope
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


def _direct_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    recipient = accepted.get("recipient_participant_id")
    if type(recipient) is not str or recipient == "":
        return None
    flags = []
    for name in ("proof_present", "metadata_allowed", "readable"):
        value = accepted.get(name)
        if type(value) is not bool:
            return None
        flags.append(1 if value else 0)
    return (recipient, *flags)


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


def store_direct_envelope(
    conn: sqlite3.Connection,
    *,
    message_id: object = None,
    room_id: object = None,
    sender_participant_id: object = None,
    sender_identity_id: object = None,
    recipient_participant_id: object = None,
    auth_proof: object = None,
    timestamp: object = None,
    body_encrypted: object = None,
    delivery_metadata: object = None,
    persist_metadata: object = False,
    persist_body: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one direct envelope. The same recipient does not write again."""
    accepted = check_direct_envelope(
        message_id=message_id,
        room_id=room_id,
        sender_participant_id=sender_participant_id,
        sender_identity_id=sender_identity_id,
        recipient_participant_id=recipient_participant_id,
        auth_proof=auth_proof,
        timestamp=timestamp,
        body_encrypted=body_encrypted,
        delivery_metadata=delivery_metadata,
        persist_metadata=persist_metadata,
        persist_body=persist_body,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "direct_envelope" or not _quiet(accepted):
        return accepted
    key = _direct_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["body_stored"] is not False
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
