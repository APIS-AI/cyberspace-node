"""Store one live shard open question after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A question is written only after check_shard_open accepts it.
This module does not copy those rules.
The row records the kind, the question, the open bit, and that the row
is readable.
The check returns the question and the open bit, so those stay on the row.
The open bit is true.
The question stays open.
Sharing stays off.
Signing stays off.
A GPU class is not a budget.
Partial render stays out of scope.
There is no locked schema.
An enabled bit stays off the row.
A used-for-budget bit stays off the row.
An in-scope bit stays off the row.
A schema-locked bit stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the question.
The same question does not write again.
An explicit false enabled bit does not write again.
An explicit false used-for-budget bit does not write again.
An explicit false in-scope bit does not write again.
An explicit false schema-locked bit does not write again.
Those values are not the row.
The four questions are sharing, signing, gpu_class, and partial_render.
A different question is another row.
A question of only spaces is not a row.
A case-different question is not a row.
An empty question is not a row.
A different open bit for that question is history_rewrite and leaves the
row.
A different readable bit for that question is history_rewrite and leaves
the row.
A kind that is not a shard open returns without a write.
A question that is missing, not a string, empty, or not one of the four
is history_rewrite.
A string subclass is not a string.
An open bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an enabled bit, a used-for-budget bit, an in-scope
bit, a schema-locked bit, a balance, or a SOL hold is history_rewrite
when that value is not false.
A missing enabled bit still records the row.
A missing used-for-budget bit still records the row.
A missing in-scope bit still records the row.
A missing schema-locked bit still records the row.
A bad question, sharing turned on, signing turned on, a closed question,
a GPU class used as a budget, partial render in scope, a locked schema,
and a dishonest flag stay off the row.
A string subclass question passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not turn sharing on.
It does not turn signing on.
It does not lock a schema.
It does not budget a GPU class.
It does not bring partial render into scope.
It does not store an enabled bit.
It does not store a schema-locked bit.
It does not store a private key.
The claim is readable.
The question stays open.
Sharing stays off.
Signing stays off.
A GPU class is not a budget.
Partial render stays out of scope.
There is no locked schema.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_shard_open import (
    ObservationError,
    check_shard_open,
)

_TABLE = "live_shard_open"
_KIND = "shard_open"
_QUESTIONS = ("sharing", "signing", "gpu_class", "partial_render")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "enabled",
    "used_for_budget",
    "in_scope",
    "schema_locked",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_shard_open (
    kind TEXT NOT NULL,
    question TEXT NOT NULL,
    open INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, question)
)
"""

_INSERT = """
INSERT INTO live_shard_open (
    kind, question, open, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, question, open, readable
FROM live_shard_open
WHERE kind = ? AND question = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_shard_open table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_shard_open_no_update",
        """
        CREATE TRIGGER live_shard_open_no_update
        BEFORE UPDATE ON live_shard_open
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_shard_open_no_delete",
        """
        CREATE TRIGGER live_shard_open_no_delete
        BEFORE DELETE ON live_shard_open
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


def _question(value: object) -> str:
    if type(value) is not str or value not in _QUESTIONS:
        raise ObservationError("history_rewrite")
    return value


def _open_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    question = _question(accepted.get("question"))
    _true_bit(accepted, "open")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        question,
        1,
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


def store_shard_open(
    conn: sqlite3.Connection,
    *,
    question: object,
    enabled: object = False,
    used_for_budget: object = False,
    in_scope: object = False,
    schema_locked: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one open question. The same question does not write again."""
    accepted = check_shard_open(
        question=question,
        enabled=enabled,
        used_for_budget=used_for_budget,
        in_scope=in_scope,
        schema_locked=schema_locked,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _open_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
