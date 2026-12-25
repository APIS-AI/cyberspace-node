"""Store one live client-context claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_client_context accepts it.
This module does not copy those rules.
The row records the kind, that the context is not canonical, and that the
row is readable.
The check returns the canonical bit, so it stays on the row.
The context ref, the local fields, the KLAW-session flag, the canonical-leak
flag, the protocol-fork flag, and the private-key flag stay off the row.
There is one accepted row.
The same claim does not write again.
Another ref is the same row.
An empty field list is the same row.
Each accepted local field is the same row.
A repeated field is the same row.
A different field order is the same row.
A different canonical bit or readable bit on that row is history_rewrite
and leaves the row.
A kind that is not a client context returns without a write.
A canonical bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a ref, a field list, a KLAW session, a canonical leak,
a protocol fork, or a private key is history_rewrite.
A bad ref, a bad field, a KLAW session leak, a canonical leak, a protocol
fork, a private key, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store a private key.
It does not read, write, or generate a private key.
It does not publish the local context.
A client context is local, and it is not canonical.
"""

from __future__ import annotations

import sqlite3

from sprawl_client_context import (
    ObservationError,
    check_client_context,
)

_TABLE = "live_client_context"
_KIND = "client_context"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "client_context_ref",
    "local_fields",
    "leaks_klaw_session",
    "treats_local_as_canonical",
    "klaw_is_protocol",
    "includes_private_key",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_client_context (
    kind TEXT NOT NULL,
    canonical INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_client_context (
    kind, canonical, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, canonical, readable
FROM live_client_context
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_client_context table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_client_context_no_update",
        """
        CREATE TRIGGER live_client_context_no_update
        BEFORE UPDATE ON live_client_context
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_client_context_no_delete",
        """
        CREATE TRIGGER live_client_context_no_delete
        BEFORE DELETE ON live_client_context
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


def _context_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    canonical = _bool_bit(accepted, "canonical")
    readable = _bool_bit(accepted, "readable")
    if canonical is not False:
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


def store_client_context(
    conn: sqlite3.Connection,
    *,
    client_context_ref: object,
    local_fields: object,
    leaks_klaw_session: object = False,
    treats_local_as_canonical: object = False,
    klaw_is_protocol: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    includes_private_key: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_client_context(
        client_context_ref=client_context_ref,
        local_fields=local_fields,
        leaks_klaw_session=leaks_klaw_session,
        treats_local_as_canonical=treats_local_as_canonical,
        klaw_is_protocol=klaw_is_protocol,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        includes_private_key=includes_private_key,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _context_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
