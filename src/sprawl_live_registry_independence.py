"""Store one live registry-independence claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_registry_independence accepts it.
This module does not copy those rules.
The row records the kind, that the node is standalone, that the registry
is standalone, that KLAW is not required, and that the row is readable.
The caller's deferred name stays off the row.
The check does not return it.
There is one accepted row.
The same claim does not write again.
A different standalone bit, KLAW bit, or readable bit on that row is
history_rewrite and leaves the row.
A kind that is not registry independence returns without a write.
A standalone bit that is missing, not a bool, or not true is
history_rewrite.
A KLAW bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A node that is not standalone, a registry that is not standalone, a
required KLAW, a deferred feature, a retired ledger, a bad deferred
name, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not start a service.
It does not build a commerce ledger.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_registry_independence import (
    ObservationError,
    check_registry_independence,
)

_TABLE = "live_registry_independence"
_KIND = "registry_independence"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_registry_independence (
    kind TEXT NOT NULL,
    node_standalone INTEGER NOT NULL,
    registry_standalone INTEGER NOT NULL,
    klaw_required INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_registry_independence (
    kind, node_standalone, registry_standalone, klaw_required, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, node_standalone, registry_standalone, klaw_required, readable
FROM live_registry_independence
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_registry_independence table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_registry_independence_no_update",
        """
        CREATE TRIGGER live_registry_independence_no_update
        BEFORE UPDATE ON live_registry_independence
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_registry_independence_no_delete",
        """
        CREATE TRIGGER live_registry_independence_no_delete
        BEFORE DELETE ON live_registry_independence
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


def _independence_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    node_standalone = _bool_bit(accepted, "node_standalone")
    registry_standalone = _bool_bit(accepted, "registry_standalone")
    klaw_required = _bool_bit(accepted, "klaw_required")
    readable = _bool_bit(accepted, "readable")
    if node_standalone is not True:
        raise ObservationError("history_rewrite")
    if registry_standalone is not True:
        raise ObservationError("history_rewrite")
    if klaw_required is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 1, 1, 0, 1)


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


def store_registry_independence(
    conn: sqlite3.Connection,
    *,
    node_standalone: object,
    registry_standalone: object,
    klaw_required: object,
    deferred: object = None,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_registry_independence(
        node_standalone=node_standalone,
        registry_standalone=registry_standalone,
        klaw_required=klaw_required,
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
    key = _independence_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
