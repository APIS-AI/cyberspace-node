"""Store one live benchmark threat after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A threat is written only after check_benchmark_threat accepts it.
This module does not copy those rules.
The row records the kind, the shard hash, the attack, the within-policy
bit, and that the row is readable.
The check returns the shard hash, the attack, and the within-policy bit,
so those stay on the row.
The within-policy bit is true.
No creator attack forces a client past its local policy.
A ghost bit stays off the row.
A blacklist stays off the row.
A remeasure bit stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard hash and the attack.
The same hash and attack do not write again.
A different ghost bit does not write again.
A different blacklist does not write again.
A different remeasure bit does not write again.
Those values are not the row.
A shard hash of only spaces is stored as given.
An empty shard hash is not a row.
A different shard hash is another row.
A case-different shard hash is another row.
A different attack on that hash is another row.
A different within-policy bit for that hash and attack is history_rewrite
and leaves the row.
A different readable bit for that hash and attack is history_rewrite and
leaves the row.
A kind that is not a benchmark threat returns without a write.
A shard hash that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
An attack that is missing, not a string, empty, or not one of the six is
history_rewrite.
A within-policy bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a ghost bit, a blacklist, a remeasure bit, a balance,
or a SOL hold is history_rewrite when that value is not false.
A missing ghost bit still records the row.
A missing blacklist still records the row.
A missing remeasure bit still records the row.
A bad hash, a bad attack, forced over policy, no ghost, not blacklisted,
a bad blacklist, the same hash, still ghost, and a dishonest flag stay
off the row.
A string subclass shard hash passes the check and is history_rewrite.
It is not a row.
A string subclass attack passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not run a shard.
It does not store a blacklist.
It does not store a ghost bit.
It does not store a remeasure bit.
It does not store a private key.
The claim is readable.
No creator attack forces a client past its local policy.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_benchmark_threat import (
    ObservationError,
    check_benchmark_threat,
)

_TABLE = "live_benchmark_threat"
_KIND = "benchmark_threat"
_ATTACKS = ("timeout", "crash", "vram_ceiling", "swap", "swarm", "measured")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "ghost",
    "blacklist",
    "remeasure",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_benchmark_threat (
    kind TEXT NOT NULL,
    shard_hash TEXT NOT NULL,
    attack TEXT NOT NULL,
    within_policy INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_hash, attack)
)
"""

_INSERT = """
INSERT INTO live_benchmark_threat (
    kind, shard_hash, attack, within_policy, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_hash, attack, within_policy, readable
FROM live_benchmark_threat
WHERE kind = ? AND shard_hash = ? AND attack = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_benchmark_threat table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_benchmark_threat_no_update",
        """
        CREATE TRIGGER live_benchmark_threat_no_update
        BEFORE UPDATE ON live_benchmark_threat
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_benchmark_threat_no_delete",
        """
        CREATE TRIGGER live_benchmark_threat_no_delete
        BEFORE DELETE ON live_benchmark_threat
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


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _attack(value: object) -> str:
    if type(value) is not str or value not in _ATTACKS:
        raise ObservationError("history_rewrite")
    return value


def _threat_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_hash = _text(accepted.get("shard_hash"))
    attack = _attack(accepted.get("attack"))
    _true_bit(accepted, "within_policy")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        shard_hash,
        attack,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_benchmark_threat(
    conn: sqlite3.Connection,
    *,
    shard_hash: object,
    attack: object,
    ghost: object = True,
    blacklist: object = False,
    remeasure: object = False,
    within_policy: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one benchmark threat. The same hash and attack do not write again."""
    accepted = check_benchmark_threat(
        shard_hash=shard_hash,
        attack=attack,
        ghost=ghost,
        blacklist=blacklist,
        remeasure=remeasure,
        within_policy=within_policy,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _threat_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
