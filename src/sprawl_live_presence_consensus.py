"""Store one live presence consensus after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A consensus is written only after check_presence_consensus accepts it.
This module does not copy those rules.
The row records the kind, the node, the nonce, the count, that the hash has
no room placement, and that the row is readable.
The check returns the node, the nonce, the count, and the room-placement bit,
so those stay on the row.
The room-placement bit is false. The presence hash has no room placement.
The nonce and the count are ints, so they are text.
A bool is not an int. A float is not an int.
The participant set stays off the row.
The compared nonce stays off the row.
A room list stays off the row.
A mismatch and a grace stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the node, the nonce, and the count.
The same node, nonce, and count do not write again.
A different set with the same count does not write again.
A different order does not write again.
A false flag does not change the row.
A grace mismatch does not change the row.
An empty room list does not change the row.
Those bits are not the row.
A whitespace node is its own row.
A different node is another row.
A different nonce is another row.
A different count is another row.
An empty set is count zero.
A zero nonce is its own row.
A different room-placement bit for that node, nonce, and count is
history_rewrite and leaves the row.
A different readable bit for that node, nonce, and count is history_rewrite
and leaves the row.
A kind that is not presence consensus returns without a write.
A node that is missing, not a string, or empty is history_rewrite.
A nonce that is missing, not an int, or negative is history_rewrite.
A count that is missing, not an int, or negative is history_rewrite.
A room-placement bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names the set, the compared nonce, a room list, a mismatch, a
grace, or a SOL hold is history_rewrite.
A bad node, a bad nonce, a bad set, a room in the hash, a mismatched nonce, a
persistent mismatch, and a dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not publish presence.
It does not store the set.
It does not store a private key.
The claim is readable.
The presence hash has no room placement.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_presence_consensus import (
    ObservationError,
    check_presence_consensus,
)

_TABLE = "live_presence_consensus"
_KIND = "presence_consensus"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "participant_ids",
    "compared_nonce",
    "room_ids",
    "mismatch",
    "grace",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_presence_consensus (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    presence_nonce TEXT NOT NULL,
    set_count TEXT NOT NULL,
    room_placement INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, node_id, presence_nonce, set_count)
)
"""

_INSERT = """
INSERT INTO live_presence_consensus (
    kind, node_id, presence_nonce, set_count, room_placement, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, node_id, presence_nonce, set_count, room_placement, readable
FROM live_presence_consensus
WHERE kind = ? AND node_id = ? AND presence_nonce = ? AND set_count = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_presence_consensus table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_presence_consensus_no_update",
        """
        CREATE TRIGGER live_presence_consensus_no_update
        BEFORE UPDATE ON live_presence_consensus
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_presence_consensus_no_delete",
        """
        CREATE TRIGGER live_presence_consensus_no_delete
        BEFORE DELETE ON live_presence_consensus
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


def _whole(value: object) -> str:
    if type(value) is not int or value < 0:
        raise ObservationError("history_rewrite")
    return str(value)


def _consensus_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    node_id = accepted.get("node_id")
    if type(node_id) is not str or node_id == "":
        raise ObservationError("history_rewrite")
    nonce = _whole(accepted.get("presence_nonce"))
    count = _whole(accepted.get("count"))
    placed = _bool_bit(accepted, "room_placement")
    if placed is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        node_id,
        nonce,
        count,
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
        (key[0], key[1], key[2], key[3]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_presence_consensus(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    presence_nonce: object,
    participant_ids: object,
    compared_nonce: object,
    room_ids: object = None,
    mismatch: object = False,
    grace: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one consensus. The same node, nonce, and count do not write again."""
    accepted = check_presence_consensus(
        node_id=node_id,
        presence_nonce=presence_nonce,
        participant_ids=participant_ids,
        compared_nonce=compared_nonce,
        room_ids=room_ids,
        mismatch=mismatch,
        grace=grace,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _consensus_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
