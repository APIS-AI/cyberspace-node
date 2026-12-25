"""Store one live shard cost origin after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A cost origin is written only after check_shard_cost_origin accepts it.
This module does not copy those rules.
The row records the kind, the shard, the client-measures bit, and that the row
is readable.
The check returns the shard and the client-measures bit, so those stay on the
row.
The client-measures bit is true.
The client measures.
Cost cannot originate at the creator.
There is no network engine budget.
A client measurement input stays off the row.
A creator declaration stays off the row.
A network budget stays off the row.
An authoritative cost stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard.
The same shard does not write again.
A client measurement does not write again.
A false flag does not change the row.
Those bits are not the row.
A shard id of only spaces is stored as given.
An empty shard is not a row.
A different shard is another row.
A different client-measures bit for that shard is history_rewrite and leaves
the row.
A different readable bit for that shard is history_rewrite and leaves the row.
A kind that is not a shard cost origin returns without a write.
A shard that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A client-measures bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a client measurement input, a creator declaration, a
network budget, an authoritative cost, a balance, or a SOL hold is
history_rewrite when that value is not false.
A missing client-measurement input still records the row.
A missing network budget still records the row.
A bad shard, a creator declaration, a network budget, an authoritative cost,
and a dishonest flag stay off the row.
A string subclass shard is bad_shard and is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not measure a shard.
It does not store a client measurement input.
It does not store a creator declaration.
It does not store a network budget.
It does not store an authoritative cost.
It does not store a private key.
The claim is readable.
The client measures.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_shard_cost_origin import (
    ObservationError,
    check_shard_cost_origin,
)

_TABLE = "live_shard_cost_origin"
_KIND = "shard_cost_origin"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "measured_by_client",
    "creator_declared",
    "network_budget",
    "authoritative_cost",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_shard_cost_origin (
    kind TEXT NOT NULL,
    shard_id TEXT NOT NULL,
    client_measures INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_id)
)
"""

_INSERT = """
INSERT INTO live_shard_cost_origin (
    kind, shard_id, client_measures, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_id, client_measures, readable
FROM live_shard_cost_origin
WHERE kind = ? AND shard_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_shard_cost_origin table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_shard_cost_origin_no_update",
        """
        CREATE TRIGGER live_shard_cost_origin_no_update
        BEFORE UPDATE ON live_shard_cost_origin
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_shard_cost_origin_no_delete",
        """
        CREATE TRIGGER live_shard_cost_origin_no_delete
        BEFORE DELETE ON live_shard_cost_origin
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


def _shard(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _origin_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_id = _shard(accepted.get("shard_id"))
    _true_bit(accepted, "client_measures")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        shard_id,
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


def store_shard_cost_origin(
    conn: sqlite3.Connection,
    *,
    shard_id: object,
    measured_by_client: object = True,
    creator_declared: object = False,
    network_budget: object = False,
    authoritative_cost: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one cost origin. The same shard does not write again."""
    accepted = check_shard_cost_origin(
        shard_id=shard_id,
        measured_by_client=measured_by_client,
        creator_declared=creator_declared,
        network_budget=network_budget,
        authoritative_cost=authoritative_cost,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _origin_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
