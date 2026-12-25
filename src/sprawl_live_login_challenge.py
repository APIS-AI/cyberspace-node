"""Store one live login challenge after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A challenge is written only after check_login_challenge accepts it.
This module does not copy those rules.
The row records the node, that the challenge is not signed, that no
token is issued, and that it is single-use.
The nonce, the times, and the bound node stay off the row.
The same node does not write again.
A different node keeps its own row.
A different signed bit, token bit, single-use bit, or readable bit on
that row is history_rewrite and leaves the row.
A signed bit that is not false is history_rewrite.
A token bit that is not false is history_rewrite.
A single-use bit that is not true is history_rewrite.
A readable bit that is not true is history_rewrite.
A node id that is empty is history_rewrite.
A missing node, a missing nonce, a bad time, a missing TTL, a wrong
node, a reused challenge, an expired challenge, unproven ownership, an
unproven session, a session treated as ownership, a dishonest flag, and
a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not sign a challenge.
It does not issue a token.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_login_challenge import ObservationError, check_login_challenge

_TABLE = "live_login_challenge"
_QUIET = (
    "stored",
    "readable",
    "signed",
    "token_issued",
    "single_use",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_login_challenge (
    node_id TEXT NOT NULL,
    signed INTEGER NOT NULL,
    token_issued INTEGER NOT NULL,
    single_use INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (node_id)
)
"""

_INSERT = """
INSERT INTO live_login_challenge (
    node_id, signed, token_issued, single_use, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT node_id, signed, token_issued, single_use, readable
FROM live_login_challenge
WHERE node_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_login_challenge table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_login_challenge_no_update",
        """
        CREATE TRIGGER live_login_challenge_no_update
        BEFORE UPDATE ON live_login_challenge
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_login_challenge_no_delete",
        """
        CREATE TRIGGER live_login_challenge_no_delete
        BEFORE DELETE ON live_login_challenge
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
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _text(accepted: dict[str, object], name: str) -> str:
    value = accepted.get(name)
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _challenge_key(accepted: dict[str, object]) -> tuple[object, ...]:
    node_id = _text(accepted, "node_id")
    signed = _bool_bit(accepted, "signed")
    token_issued = _bool_bit(accepted, "token_issued")
    single_use = _bool_bit(accepted, "single_use")
    readable = _bool_bit(accepted, "readable")
    if signed is not False:
        raise ObservationError("history_rewrite")
    if token_issued is not False:
        raise ObservationError("history_rewrite")
    if single_use is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (node_id, 0, 0, 1, 1)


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


def store_login_challenge(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    nonce: object,
    issued_at: object,
    expires_at: object,
    now: object,
    bound_node_id: object,
    used: object = False,
    registry_owns_key: object = True,
    node_owns_session: object = True,
    session_is_ownership: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one node. The same node does not write again."""
    accepted = check_login_challenge(
        node_id=node_id,
        nonce=nonce,
        issued_at=issued_at,
        expires_at=expires_at,
        now=now,
        bound_node_id=bound_node_id,
        used=used,
        registry_owns_key=registry_owns_key,
        node_owns_session=node_owns_session,
        session_is_ownership=session_is_ownership,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "login_challenge" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _challenge_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
