"""Store one live ALH decision after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A decision is written only after check_alh_decision accepts it.
This module does not copy those rules.
The row records the kind, the bundle, the state, and that the row is readable.
The check returns the bundle and the state, so those stay on the row.
The states are accepted_native, accepted_translated,
accepted_portable_fallback, accepted_declared_fallback, rejected_revoked,
rejected_untrusted, rejected_input_scope, rejected_budget,
rejected_backend_invalid, and rejected_policy.
An observable bit stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the bundle and the state.
The same bundle and state do not write again.
An observable decision does not write again.
A false flag does not change the row.
Those bits are not the row.
A bundle id of only spaces is stored as given.
An empty bundle is not a row.
A state that is not one of the ten is not a row.
A different bundle is another row.
A different state is another row.
A different readable bit for that bundle and state is history_rewrite and leaves
the row.
A kind that is not an ALH decision returns without a write.
A bundle that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A state that is missing, not a string, or not one of the ten is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an observable bit, a balance, or a SOL hold is
history_rewrite when that value is not false.
A missing observable bit still records the row.
A bad bundle, a bad state, a hidden decision, and a dishonest flag stay off
the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide a bundle.
It does not store an observable bit.
It does not store a private key.
The claim is readable.
The decision is observable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_decision import (
    ObservationError,
    check_alh_decision,
)

_TABLE = "live_alh_decision"
_KIND = "alh_decision"
_STATES = (
    "accepted_native",
    "accepted_translated",
    "accepted_portable_fallback",
    "accepted_declared_fallback",
    "rejected_revoked",
    "rejected_untrusted",
    "rejected_input_scope",
    "rejected_budget",
    "rejected_backend_invalid",
    "rejected_policy",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "observable",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_decision (
    kind TEXT NOT NULL,
    bundle_id TEXT NOT NULL,
    state TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, bundle_id, state)
)
"""

_INSERT = """
INSERT INTO live_alh_decision (
    kind, bundle_id, state, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, bundle_id, state, readable
FROM live_alh_decision
WHERE kind = ? AND bundle_id = ? AND state = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_decision table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_decision_no_update",
        """
        CREATE TRIGGER live_alh_decision_no_update
        BEFORE UPDATE ON live_alh_decision
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_decision_no_delete",
        """
        CREATE TRIGGER live_alh_decision_no_delete
        BEFORE DELETE ON live_alh_decision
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


def _bundle(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _state(value: object) -> str:
    if type(value) is not str or value not in _STATES:
        raise ObservationError("history_rewrite")
    return value


def _decision_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    bundle_id = _bundle(accepted.get("bundle_id"))
    state = _state(accepted.get("state"))
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        bundle_id,
        state,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_alh_decision(
    conn: sqlite3.Connection,
    *,
    bundle_id: object,
    state: object,
    observable: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one decision. The same bundle and state do not write again."""
    accepted = check_alh_decision(
        bundle_id=bundle_id,
        state=state,
        observable=observable,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _decision_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
