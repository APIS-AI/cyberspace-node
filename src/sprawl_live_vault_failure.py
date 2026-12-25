"""Store one live vault failure after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A failure is written only after check_vault_failure accepts it.
This module does not copy those rules.
The row records the kind, the home, the failure, the recovery, that ownership
stays intact, and that the row is readable.
The check returns the home, the failure, the recovery, and the ownership bit,
so those stay on the row.
The ownership bit is true. Ownership stays intact.
The failure is the check's failure.
The recovery is the check's recovery.
Destroying the canonical inventory and stealing ownership stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the home, the failure, and the recovery.
The same home, failure, and recovery do not write again.
A false flag does not change the row.
A whitespace home is its own row.
A different home is another row.
A different failure is another row.
A different recovery is another row.
A different ownership bit for that home, failure, and recovery is
history_rewrite and leaves the row.
A different readable bit for that home, failure, and recovery is
history_rewrite and leaves the row.
A kind that is not vault failure returns without a write.
A home that is missing, not a string, or empty is history_rewrite.
A failure that is missing, not a string, or not a member is history_rewrite.
A recovery that is missing, not a string, or not a member is history_rewrite.
An ownership bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names destroying the canonical inventory, stealing ownership, or
a SOL hold is history_rewrite.
A bad home, a bad failure, a bad recovery, and a dishonest flag stay off the
row.
Destroying the inventory, stealing ownership, a SOL hold, a written balance,
and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not destroy the canonical inventory.
It does not steal ownership.
It does not store a private key.
The claim is readable.
The ownership bit stays true.
Ownership stays intact.
A world failure, a vault failure, and an abuse failure are different rows.
An export, a replication, and a partner recovery are different rows.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_vault_failure import (
    ObservationError,
    check_vault_failure,
)

_TABLE = "live_vault_failure"
_KIND = "vault_failure"
_FAILURES = ("world", "vault", "abuse")
_RECOVERIES = ("export", "replication", "partner")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "destroys_canonical",
    "steals_ownership",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_vault_failure (
    kind TEXT NOT NULL,
    home_id TEXT NOT NULL,
    failure TEXT NOT NULL,
    recovery TEXT NOT NULL,
    ownership_intact INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, home_id, failure, recovery)
)
"""

_INSERT = """
INSERT INTO live_vault_failure (
    kind, home_id, failure, recovery, ownership_intact, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, home_id, failure, recovery, ownership_intact, readable
FROM live_vault_failure
WHERE kind = ? AND home_id = ? AND failure = ? AND recovery = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_vault_failure table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_vault_failure_no_update",
        """
        CREATE TRIGGER live_vault_failure_no_update
        BEFORE UPDATE ON live_vault_failure
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_vault_failure_no_delete",
        """
        CREATE TRIGGER live_vault_failure_no_delete
        BEFORE DELETE ON live_vault_failure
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


def _member(
    accepted: dict[str, object],
    name: str,
    allowed: tuple[str, ...],
) -> str:
    value = accepted.get(name)
    if type(value) is not str or value not in allowed:
        raise ObservationError("history_rewrite")
    return value


def _failure_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    home_id = accepted.get("home_id")
    if type(home_id) is not str or home_id == "":
        raise ObservationError("history_rewrite")
    failure = _member(accepted, "failure", _FAILURES)
    recovery = _member(accepted, "recovery", _RECOVERIES)
    ownership = _bool_bit(accepted, "ownership_intact")
    if ownership is not True:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        home_id,
        failure,
        recovery,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2], key[3])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_vault_failure(
    conn: sqlite3.Connection,
    *,
    home_id: object,
    failure: object,
    recovery: object = "export",
    destroys_canonical: object = False,
    steals_ownership: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one failure. The same home, failure, and recovery do not write again."""
    accepted = check_vault_failure(
        home_id=home_id,
        failure=failure,
        recovery=recovery,
        destroys_canonical=destroys_canonical,
        steals_ownership=steals_ownership,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _failure_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
