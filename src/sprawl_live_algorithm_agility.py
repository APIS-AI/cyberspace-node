"""Store one live algorithm agility after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A key type is written only after check_algorithm_agility accepts it.
This module does not copy those rules.
The row records the key type, whether it is post-quantum ready, that
it is not verified, and that it is not one algorithm forever.
The allowlist, the downgrade, and the post-quantum-only flag stay off
the row.
The same key type does not write again.
A different key type keeps its own row.
ml_dsa and slh_dsa are post-quantum ready.
Any other accepted key type is not.
A different readiness bit, verified bit, one-forever bit, or readable
bit on that row is history_rewrite and leaves the row.
A key type that is empty is history_rewrite.
A readiness bit that does not match the key type is history_rewrite.
A verified bit that is not false is history_rewrite.
A one-forever bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
One algorithm forever, a downgrade, a post-quantum-only flag, a missing
allowlist, a missing key type, a weak algorithm, a dishonest flag, and
a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_algorithm_agility import ObservationError, check_algorithm_agility

_TABLE = "live_algorithm_agility"
_PQ = frozenset({"ml_dsa", "slh_dsa"})
_QUIET = (
    "stored",
    "readable",
    "verified",
    "one_forever",
    "pq_ready",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_algorithm_agility (
    key_type TEXT NOT NULL,
    pq_ready INTEGER NOT NULL,
    verified INTEGER NOT NULL,
    one_forever INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (key_type)
)
"""

_INSERT = """
INSERT INTO live_algorithm_agility (
    key_type, pq_ready, verified, one_forever, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT key_type, pq_ready, verified, one_forever, readable
FROM live_algorithm_agility
WHERE key_type = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_algorithm_agility table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_algorithm_agility_no_update",
        """
        CREATE TRIGGER live_algorithm_agility_no_update
        BEFORE UPDATE ON live_algorithm_agility
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_algorithm_agility_no_delete",
        """
        CREATE TRIGGER live_algorithm_agility_no_delete
        BEFORE DELETE ON live_algorithm_agility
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


def _text(accepted: dict[str, object], name: str) -> str:
    value = accepted.get(name)
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _agility_key(accepted: dict[str, object]) -> tuple[object, ...]:
    key_type = _text(accepted, "key_type")
    pq_ready = _bool_bit(accepted, "pq_ready")
    verified = _bool_bit(accepted, "verified")
    one_forever = _bool_bit(accepted, "one_forever")
    readable = _bool_bit(accepted, "readable")
    if pq_ready is not (key_type in _PQ):
        raise ObservationError("history_rewrite")
    if verified is not False:
        raise ObservationError("history_rewrite")
    if one_forever is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (key_type, 1 if key_type in _PQ else 0, 0, 0, 1)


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


def store_algorithm_agility(
    conn: sqlite3.Connection,
    *,
    key_type: object,
    allowlist: object,
    assumes_one_forever: object = False,
    downgrade: object = False,
    pq_only: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one key type. The same key type does not write again."""
    accepted = check_algorithm_agility(
        key_type=key_type,
        allowlist=allowlist,
        assumes_one_forever=assumes_one_forever,
        downgrade=downgrade,
        pq_only=pq_only,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "algorithm_agility" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _agility_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
