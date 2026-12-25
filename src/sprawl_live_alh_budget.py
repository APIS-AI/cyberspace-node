"""Store one live ALH budget after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A budget is written only after check_alh_budget accepts it.
This module does not copy those rules.
The row records the kind, the bundle, the governor grant bit, the premium
baseline bit, and that the row is readable.
The check returns the bundle, the governor grant bit, and the premium baseline
bit, so those stay on the row.
The governor grant bit is true.
The governor grants the budget.
The premium baseline bit is false.
A premium tier is not the baseline.
A backend stays off the row.
A tick rate stays off the row.
A time slice stays off the row.
A memory budget stays off the row.
A concurrency stays off the row.
A request stays off the row.
A governor-grant input stays off the row.
A hardware claim stays off the row.
A premium requirement stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the bundle.
The same bundle does not write again.
A requested budget does not write again.
The governor granting does not write again.
A false hardware claim does not write again.
A false premium requirement does not write again.
A different backend does not write again.
A different tick rate does not write again.
A different time slice does not write again.
A different memory budget does not write again.
A different concurrency does not write again.
A false flag does not change the row.
Those bits are not the row.
A bundle id of only spaces is stored as given.
An empty bundle is not a row.
A different bundle is another row.
A different governor grant bit for that bundle is history_rewrite and leaves
the row.
A different premium baseline bit for that bundle is history_rewrite and leaves
the row.
A different readable bit for that bundle is history_rewrite and leaves the row.
A kind that is not an ALH budget returns without a write.
A bundle that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A governor grant bit that is missing, not a bool, or not true is
history_rewrite.
A premium baseline bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a backend, a tick rate, a time slice, a memory budget, a
concurrency, a request, a governor-grant input, a hardware claim, a premium
requirement, a balance, or a SOL hold is history_rewrite when that value is
not false.
A missing backend still records the row.
A missing request still records the row.
A bad budget, a budget that was not requested, a bundle that grants itself, a
hardware claim, a premium baseline, and a dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not grant a budget.
It does not store a backend.
It does not store a tick rate.
It does not store a time slice.
It does not store a memory budget.
It does not store a concurrency.
It does not store a request.
It does not store a hardware claim.
It does not store a premium requirement.
It does not store a private key.
The claim is readable.
The governor grants the budget.
A premium tier is not the baseline.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_budget import (
    ObservationError,
    check_alh_budget,
)

_TABLE = "live_alh_budget"
_KIND = "alh_budget"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "requested",
    "granted_by_governor",
    "claims_hardware",
    "premium_required",
    "backend",
    "tick_rate",
    "time_slice",
    "memory_budget",
    "concurrency",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_budget (
    kind TEXT NOT NULL,
    bundle_id TEXT NOT NULL,
    governor_grants INTEGER NOT NULL,
    premium_baseline INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, bundle_id)
)
"""

_INSERT = """
INSERT INTO live_alh_budget (
    kind, bundle_id, governor_grants, premium_baseline, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, bundle_id, governor_grants, premium_baseline, readable
FROM live_alh_budget
WHERE kind = ? AND bundle_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_budget table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_budget_no_update",
        """
        CREATE TRIGGER live_alh_budget_no_update
        BEFORE UPDATE ON live_alh_budget
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_budget_no_delete",
        """
        CREATE TRIGGER live_alh_budget_no_delete
        BEFORE DELETE ON live_alh_budget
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


def _bundle(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _budget_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    bundle_id = _bundle(accepted.get("bundle_id"))
    _true_bit(accepted, "governor_grants")
    _false_bit(accepted, "premium_baseline")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        bundle_id,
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


def store_alh_budget(
    conn: sqlite3.Connection,
    *,
    bundle_id: object,
    backend: object,
    tick_rate: object,
    time_slice: object,
    memory_budget: object,
    concurrency: object,
    requested: object = True,
    granted_by_governor: object = True,
    claims_hardware: object = False,
    premium_required: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one budget. The same bundle does not write again."""
    accepted = check_alh_budget(
        bundle_id=bundle_id,
        backend=backend,
        tick_rate=tick_rate,
        time_slice=time_slice,
        memory_budget=memory_budget,
        concurrency=concurrency,
        requested=requested,
        granted_by_governor=granted_by_governor,
        claims_hardware=claims_hardware,
        premium_required=premium_required,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _budget_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
