"""Store one live retention-minimization claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_retention_minimization accepts it.
This module does not copy those rules.
The row records the kind, that retention is minimized, and that the row is
readable.
The check returns the minimized bit, so it stays on the row.
The private-key flag, the plaintext-relay flag, the semantic-content flag,
the indefinite-history flag, the identity-log flag, and the tracking-profile
flag stay off the row.
There is one accepted row.
The same claim does not write again.
A different minimized bit or readable bit on that row is history_rewrite and
leaves the row.
A kind that is not retention minimization returns without a write.
A minimized bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that retains a private key, a plaintext relay, semantic relay
content, indefinite history, an identity log, or a tracking profile is
history_rewrite.
A private key, a plaintext relay, semantic content, indefinite history, an
identity log, a tracking profile, a dishonest flag, and a hold of SOL stay
off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not retain a private key.
It does not read, write, or generate a private key.
Metadata minimization is mandatory.
"""

from __future__ import annotations

import sqlite3

from sprawl_retention_minimization import (
    ObservationError,
    check_retention_minimization,
)

_TABLE = "live_retention_minimization"
_KIND = "retention_minimization"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "retains_private_key",
    "retains_plaintext_relay",
    "retains_semantic_relay_content",
    "retains_history_forever",
    "logs_identity_where_session_suffices",
    "merges_tracking_profile",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_retention_minimization (
    kind TEXT NOT NULL,
    minimized INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_retention_minimization (
    kind, minimized, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, minimized, readable
FROM live_retention_minimization
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_retention_minimization table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_retention_minimization_no_update",
        """
        CREATE TRIGGER live_retention_minimization_no_update
        BEFORE UPDATE ON live_retention_minimization
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_retention_minimization_no_delete",
        """
        CREATE TRIGGER live_retention_minimization_no_delete
        BEFORE DELETE ON live_retention_minimization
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


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _minimized_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    minimized = _bool_bit(accepted, "minimized")
    readable = _bool_bit(accepted, "readable")
    if minimized is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 1, 1)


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


def store_retention_minimization(
    conn: sqlite3.Connection,
    *,
    retains_private_key: object = False,
    retains_plaintext_relay: object = False,
    retains_semantic_relay_content: object = False,
    retains_history_forever: object = False,
    logs_identity_where_session_suffices: object = False,
    merges_tracking_profile: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_retention_minimization(
        retains_private_key=retains_private_key,
        retains_plaintext_relay=retains_plaintext_relay,
        retains_semantic_relay_content=retains_semantic_relay_content,
        retains_history_forever=retains_history_forever,
        logs_identity_where_session_suffices=logs_identity_where_session_suffices,
        merges_tracking_profile=merges_tracking_profile,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _minimized_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
