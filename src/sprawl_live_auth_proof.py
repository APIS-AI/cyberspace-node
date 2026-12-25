"""Store one live auth proof after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A proof is written only after check_auth_proof accepts it.
This module does not copy those rules.
The row records the participant and that the proof is bound and single-use.
The session token, the login id, the client message id, and the raw proof
stay off the row.
The same participant does not write again.
A different participant keeps its own row.
A different bound bit, single-use bit, or readable bit on that row
is history_rewrite and leaves the row.
A replay, a bad binding, and a malformed proof stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, token, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not print the session token.
"""

from __future__ import annotations

import sqlite3

from sprawl_auth_proof import ObservationError, check_auth_proof

_TABLE = "live_auth_proof"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "proof_bound",
    "single_use",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_auth_proof (
    participant_id TEXT NOT NULL,
    proof_bound INTEGER NOT NULL,
    single_use INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (participant_id)
)
"""

_INSERT = """
INSERT INTO live_auth_proof (
    participant_id, proof_bound, single_use, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT participant_id, proof_bound, single_use, readable
FROM live_auth_proof
WHERE participant_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_auth_proof table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_auth_proof_no_update",
        """
        CREATE TRIGGER live_auth_proof_no_update
        BEFORE UPDATE ON live_auth_proof
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_auth_proof_no_delete",
        """
        CREATE TRIGGER live_auth_proof_no_delete
        BEFORE DELETE ON live_auth_proof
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


def _proof_key(accepted: dict[str, object]) -> tuple[object, ...] | None:
    participant_id = accepted.get("participant_id")
    if type(participant_id) is not str or participant_id == "":
        return None
    flags = []
    for name in ("proof_bound", "single_use", "readable"):
        value = accepted.get(name)
        if type(value) is not bool:
            return None
        flags.append(1 if value else 0)
    return (participant_id, *flags)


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


def store_auth_proof(
    conn: sqlite3.Connection,
    *,
    login_id: object,
    session_token: object,
    client_message_id: object,
    participant_id: object,
    bound_login_id: object,
    bound_session_token: object,
    bound_participant_id: object,
    already_used: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one proof. The same participant does not write again."""
    accepted = check_auth_proof(
        login_id=login_id,
        session_token=session_token,
        client_message_id=client_message_id,
        participant_id=participant_id,
        bound_login_id=bound_login_id,
        bound_session_token=bound_session_token,
        bound_participant_id=bound_participant_id,
        already_used=already_used,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "auth_proof" or not _quiet(accepted):
        return accepted
    key = _proof_key(accepted)
    if key is None:
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["proof_bound"] is not True
        or accepted["single_use"] is not True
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
