"""Store one live lock envelope after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A lock envelope is written only after check_lock_envelope accepts it.
This module does not copy those rules.
The row records the lock kind, the artifact, and that the owner stays.
The proof text, the senders, the ttl, and the timestamps stay off the row.
The same kind on the same artifact does not write again.
A different kind keeps its own row.
A different artifact keeps its own row.
A different owner bit or readable bit on that row is history_rewrite
and leaves the row.
Moving the owner is refused.
A bad kind, a missing field, a bad ttl, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not print the proof text.
"""

from __future__ import annotations

import sqlite3

from sprawl_lock_envelope import ObservationError, check_lock_envelope

_TABLE = "live_lock_envelope"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "owner_moved",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_lock_envelope (
    lock_kind TEXT NOT NULL,
    artifact_id TEXT NOT NULL,
    owner_moved INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (lock_kind, artifact_id)
)
"""

_INSERT = """
INSERT INTO live_lock_envelope (
    lock_kind, artifact_id, owner_moved, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT lock_kind, artifact_id, owner_moved, readable
FROM live_lock_envelope
WHERE lock_kind = ? AND artifact_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_lock_envelope table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_lock_envelope_no_update",
        """
        CREATE TRIGGER live_lock_envelope_no_update
        BEFORE UPDATE ON live_lock_envelope
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_lock_envelope_no_delete",
        """
        CREATE TRIGGER live_lock_envelope_no_delete
        BEFORE DELETE ON live_lock_envelope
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


def _lock_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    lock_kind = accepted.get("lock_kind")
    artifact_id = accepted.get("artifact_id")
    if type(lock_kind) is not str or lock_kind == "":
        return None
    if type(artifact_id) is not str or artifact_id == "":
        return None
    flags = []
    for name in ("owner_moved", "readable"):
        value = accepted.get(name)
        if type(value) is not bool:
            return None
        flags.append(1 if value else 0)
    return (lock_kind, artifact_id, *flags)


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


def store_lock_envelope(
    conn: sqlite3.Connection,
    *,
    lock_kind: object = None,
    artifact_id: object = None,
    auth_proof: object = None,
    sender_participant_id: object = None,
    sender_identity_id: object = None,
    ttl_seconds: object = None,
    locked_by_participant_id: object = None,
    locked_by_identity_id: object = None,
    locked_at: object = None,
    expires_at: object = None,
    moves_owner: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one lock envelope. The same kind on the same artifact does not write again."""
    accepted = check_lock_envelope(
        lock_kind=lock_kind,
        artifact_id=artifact_id,
        auth_proof=auth_proof,
        sender_participant_id=sender_participant_id,
        sender_identity_id=sender_identity_id,
        ttl_seconds=ttl_seconds,
        locked_by_participant_id=locked_by_participant_id,
        locked_by_identity_id=locked_by_identity_id,
        locked_at=locked_at,
        expires_at=expires_at,
        moves_owner=moves_owner,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "lock_envelope" or not _quiet(accepted):
        return accepted
    key = _lock_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["owner_moved"] is not False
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
