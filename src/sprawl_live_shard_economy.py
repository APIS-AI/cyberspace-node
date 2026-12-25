"""Store one live shard economy after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An economy is written only after check_shard_economy accepts it.
This module does not copy those rules.
The row records the kind, the shard id, the emergent bit, the pays bit,
and that the row is readable.
The check returns the shard id, the emergent bit, and the pays bit, so
those stay on the row.
The emergent bit is true.
The outcome is emergent.
The protocol does not enforce it.
The pays bit is false.
The protocol does not pay for an efficient shard.
An enforced bit stays off the row.
A pays-efficiency bit stays off the row.
A locks-out bit stays off the row.
A same-game-state bit stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard id.
The same shard does not write again.
An explicit false enforced bit does not write again.
An explicit false pays-efficiency bit does not write again.
An explicit false locks-out bit does not write again.
An explicit true same-game-state bit does not write again.
Those values are not the row.
A shard id of only spaces is stored as given.
An empty shard id is not a row.
A different shard id is another row.
A case-different shard id is another row.
A different emergent bit for that shard is history_rewrite and leaves the
row.
A different pays bit for that shard is history_rewrite and leaves the row.
A different readable bit for that shard is history_rewrite and leaves the
row.
A kind that is not a shard economy returns without a write.
A shard id that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
An emergent bit that is missing, not a bool, or not true is history_rewrite.
A pays bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an enforced bit, a pays-efficiency bit, a locks-out
bit, a same-game-state bit, a balance, or a SOL hold is history_rewrite
when that value is not false.
A missing enforced bit still records the row.
A missing pays-efficiency bit still records the row.
A missing locks-out bit still records the row.
A missing same-game-state bit still records the row.
A bad shard, a protocol-enforced economy, a payment to the creator, a
locked-out client, a changed game state, and a dishonest flag stay off
the row.
A string subclass shard id passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not enforce an economy.
It does not pay a creator.
It does not lock a client out.
It does not store an enforced bit.
It does not store a same-game-state bit.
It does not store a private key.
The claim is readable.
The outcome is emergent.
The protocol does not pay for an efficient shard.
Game state stays the same.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_shard_economy import (
    ObservationError,
    check_shard_economy,
)

_TABLE = "live_shard_economy"
_KIND = "shard_economy"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "enforced",
    "pays_efficiency",
    "locks_out",
    "same_game_state",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_shard_economy (
    kind TEXT NOT NULL,
    shard_id TEXT NOT NULL,
    emergent INTEGER NOT NULL,
    pays INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_id)
)
"""

_INSERT = """
INSERT INTO live_shard_economy (
    kind, shard_id, emergent, pays, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_id, emergent, pays, readable
FROM live_shard_economy
WHERE kind = ? AND shard_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_shard_economy table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_shard_economy_no_update",
        """
        CREATE TRIGGER live_shard_economy_no_update
        BEFORE UPDATE ON live_shard_economy
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_shard_economy_no_delete",
        """
        CREATE TRIGGER live_shard_economy_no_delete
        BEFORE DELETE ON live_shard_economy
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


def _economy_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_id = _text(accepted.get("shard_id"))
    _true_bit(accepted, "emergent")
    pays = _bool_bit(accepted, "pays")
    if pays is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        shard_id,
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


def store_shard_economy(
    conn: sqlite3.Connection,
    *,
    shard_id: object,
    enforced: object = False,
    pays_efficiency: object = False,
    locks_out: object = False,
    same_game_state: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one shard economy. The same shard does not write again."""
    accepted = check_shard_economy(
        shard_id=shard_id,
        enforced=enforced,
        pays_efficiency=pays_efficiency,
        locks_out=locks_out,
        same_game_state=same_game_state,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _economy_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
