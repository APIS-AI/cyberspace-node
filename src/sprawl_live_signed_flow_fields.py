"""Store one live signed-flow field claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_signed_flow_fields accepts it.
This module does not copy those rules.
The row records the kind, that nothing was signed here, and that the
row is readable.
The identity, the key id, the key type, the proof payload, the nonce,
and the timestamp stay off the row.
A deferred recovery, biometric, direct-message encryption, plugin trust
web, or guardian path stays off the row.
The same claim does not write again.
A different signed bit or readable bit on that row is history_rewrite
and leaves the row.
A kind that is not signed flow fields returns without a write.
A signed bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A missing field, a deferred path, a dishonest flag, and a hold of SOL
stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not sign a payload.
It does not check a signature.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_signed_flow_fields import (
    ObservationError,
    check_signed_flow_fields,
)

_TABLE = "live_signed_flow_fields"
_KIND = "signed_flow_fields"
_QUIET = (
    "stored",
    "readable",
    "signed",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_signed_flow_fields (
    kind TEXT NOT NULL,
    signed INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_signed_flow_fields (
    kind, signed, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, signed, readable
FROM live_signed_flow_fields
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_signed_flow_fields table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_signed_flow_fields_no_update",
        """
        CREATE TRIGGER live_signed_flow_fields_no_update
        BEFORE UPDATE ON live_signed_flow_fields
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_signed_flow_fields_no_delete",
        """
        CREATE TRIGGER live_signed_flow_fields_no_delete
        BEFORE DELETE ON live_signed_flow_fields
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


def _storage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    signed = _bool_bit(accepted, "signed")
    readable = _bool_bit(accepted, "readable")
    if signed is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 0, 1)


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


def store_signed_flow_fields(
    conn: sqlite3.Connection,
    *,
    identity_id: object,
    key_id: object,
    key_type: object,
    proof_payload: object,
    nonce: object,
    timestamp: object,
    deferred: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_signed_flow_fields(
        identity_id=identity_id,
        key_id=key_id,
        key_type=key_type,
        proof_payload=proof_payload,
        nonce=nonce,
        timestamp=timestamp,
        deferred=deferred,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _storage_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
