"""Store one live node key-verification claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_node_key_verification accepts it.
This module does not copy those rules.
The row records whether the lookup was cached, that the node did not
verify the key here, and that the row is readable.
The identity and the key id stay off the row.
A public binding, an ownership claim, and a local binding stay off the row.
The same cache bit does not write again.
A different cache bit keeps its own row.
A different verified bit or readable bit on that row is history_rewrite
and leaves the row.
A kind that is not node key verification returns without a write.
A verified bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A missing identity, a missing key, an unbound key, a claim that
redefines ownership, a local binding, a bad cache flag, a dishonest
flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not query a registry.
It does not check a signature.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_node_key_verification import (
    ObservationError,
    check_node_key_verification,
)

_TABLE = "live_node_key_verification"
_KIND = "node_key_verification"
_QUIET = (
    "stored",
    "readable",
    "verified_here",
    "cache_lookup",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_node_key_verification (
    cache_lookup INTEGER NOT NULL,
    verified_here INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (cache_lookup)
)
"""

_INSERT = """
INSERT INTO live_node_key_verification (
    cache_lookup, verified_here, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT cache_lookup, verified_here, readable
FROM live_node_key_verification
WHERE cache_lookup = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_node_key_verification table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_node_key_verification_no_update",
        """
        CREATE TRIGGER live_node_key_verification_no_update
        BEFORE UPDATE ON live_node_key_verification
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_node_key_verification_no_delete",
        """
        CREATE TRIGGER live_node_key_verification_no_delete
        BEFORE DELETE ON live_node_key_verification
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
    cache_lookup = _bool_bit(accepted, "cache_lookup")
    verified_here = _bool_bit(accepted, "verified_here")
    readable = _bool_bit(accepted, "readable")
    if verified_here is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (1 if cache_lookup else 0, 0, 1)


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


def store_node_key_verification(
    conn: sqlite3.Connection,
    *,
    identity_id: object,
    key_id: object,
    public_key_bound: object = True,
    cache_lookup: object = False,
    redefines_ownership: object = False,
    local_binding: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same cache bit does not write again."""
    accepted = check_node_key_verification(
        identity_id=identity_id,
        key_id=key_id,
        public_key_bound=public_key_bound,
        cache_lookup=cache_lookup,
        redefines_ownership=redefines_ownership,
        local_binding=local_binding,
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
