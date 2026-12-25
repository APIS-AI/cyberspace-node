"""Store one live ALH audit after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An audit is written only after check_alh_audit accepts it.
This module does not copy those rules.
The row records the kind, the manifest hash, the identity bit, the global
reproduction bit, and that the row is readable.
The check returns the manifest hash, the identity bit, and the global
reproduction bit, so those stay on the row.
The identity bit is true.
The audit records identity.
The global reproduction bit is false.
Global reproduction is not required.
A portable hash stays off the row.
A backend hash stays off the row.
A creator key stays off the row.
An input surface stays off the row.
A budget stays off the row.
A fallback path stays off the row.
A decision state stays off the row.
An executed time stays off the row.
A replayed bit stays off the row.
A global reproduction input stays off the row.
A backend match stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the manifest hash.
The same manifest hash does not write again.
A replayed audit does not write again.
A matching backend does not write again.
A different portable hash does not write again.
A different backend hash does not write again.
A different creator key does not write again.
A different input surface does not write again.
A different budget does not write again.
A different fallback path does not write again.
A different decision state does not write again.
A different executed time does not write again.
A false flag does not change the row.
Those bits are not the row.
A manifest hash of only spaces is stored as given.
An empty manifest hash is not a row.
A different manifest hash is another row.
A different identity bit for that manifest hash is history_rewrite and leaves
the row.
A different global reproduction bit for that manifest hash is history_rewrite
and leaves the row.
A different readable bit for that manifest hash is history_rewrite and leaves
the row.
A kind that is not an ALH audit returns without a write.
A manifest hash that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
An identity bit that is missing, not a bool, or not true is history_rewrite.
A global reproduction bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a portable hash, a backend hash, a creator key, an input
surface, a budget, a fallback path, a decision state, an executed time, a
replayed bit, a global reproduction input, a backend match, a balance, or a
SOL hold is history_rewrite when that value is not false.
A missing portable hash still records the row.
A missing replayed bit still records the row.
A bad audit, a global reproduction, a backend mismatch, and a dishonest flag
stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not replay an execution.
It does not store a portable hash.
It does not store a backend hash.
It does not store a creator key.
It does not store an input surface.
It does not store a budget.
It does not store a fallback path.
It does not store a decision state.
It does not store an executed time.
It does not store a replayed bit.
It does not store a backend match.
It does not store a private key.
The claim is readable.
The audit records identity.
Global reproduction is not required.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_audit import (
    ObservationError,
    check_alh_audit,
)

_TABLE = "live_alh_audit"
_KIND = "alh_audit"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "portable_hash",
    "backend_hash",
    "creator_key_id",
    "input_surface",
    "budget",
    "fallback_path",
    "decision_state",
    "executed_at",
    "replayed",
    "global_repro",
    "backend_matches",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_audit (
    kind TEXT NOT NULL,
    manifest_hash TEXT NOT NULL,
    records_identity INTEGER NOT NULL,
    global_repro_required INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, manifest_hash)
)
"""

_INSERT = """
INSERT INTO live_alh_audit (
    kind, manifest_hash, records_identity, global_repro_required, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, manifest_hash, records_identity, global_repro_required, readable
FROM live_alh_audit
WHERE kind = ? AND manifest_hash = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_audit table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_audit_no_update",
        """
        CREATE TRIGGER live_alh_audit_no_update
        BEFORE UPDATE ON live_alh_audit
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_audit_no_delete",
        """
        CREATE TRIGGER live_alh_audit_no_delete
        BEFORE DELETE ON live_alh_audit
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


def _true_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not True:
        raise ObservationError("history_rewrite")
    return value


def _false_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not False:
        raise ObservationError("history_rewrite")
    return value


def _manifest(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _audit_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    manifest_hash = _manifest(accepted.get("manifest_hash"))
    _true_bit(accepted, "records_identity")
    _false_bit(accepted, "global_repro_required")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        manifest_hash,
        1,
        0,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_alh_audit(
    conn: sqlite3.Connection,
    *,
    manifest_hash: object,
    portable_hash: object,
    backend_hash: object,
    creator_key_id: object,
    input_surface: object,
    budget: object,
    fallback_path: object,
    decision_state: object,
    executed_at: object,
    replayed: object = False,
    global_repro: object = False,
    backend_matches: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one audit. The same manifest hash does not write again."""
    accepted = check_alh_audit(
        manifest_hash=manifest_hash,
        portable_hash=portable_hash,
        backend_hash=backend_hash,
        creator_key_id=creator_key_id,
        input_surface=input_surface,
        budget=budget,
        fallback_path=fallback_path,
        decision_state=decision_state,
        executed_at=executed_at,
        replayed=replayed,
        global_repro=global_repro,
        backend_matches=backend_matches,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _audit_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
