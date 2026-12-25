"""Store one live scaffold agent after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An agent is written only after check_scaffold_agent accepts it.
This module does not copy those rules.
The check returns kind scaffold_agent, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold swap row.
The table is live_scaffold_agent.
This is not live_scaffold_swap.
This store does not call that store.
This store does not call the carrier store.
The swap row is not replaced.
An agent reads the scene card, the room messages, and the positions for that
room.
reads_scene, reads_messages, and reads_positions stay on the row as true and
are not the key.
A false one of those is history_rewrite.
A missing one still records as true.
Running the scaffold view or the neural viewport stays off the row.
runs_scaffold and runs_neural stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
draws stays on the row as false and is not the key.
A true draws is history_rewrite.
A missing draws still records as false.
Those six are not the key.
A different one of those for the same three is history_rewrite.
Uniqueness is node_id, reader_id, and room_id.
The same three do not write again.
The check does not draw.
This store does not draw.
A missing kind still records as scaffold_agent.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not draw.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_agent import ObservationError, check_scaffold_agent

_TABLE = "live_scaffold_agent"
_KIND = "scaffold_agent"
_TRUE = (
    "reads_scene",
    "reads_messages",
    "reads_positions",
)
_FALSE = (
    "runs_scaffold",
    "runs_neural",
    "draws",
)
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
    "runs",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_scaffold_agent (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    reader_id TEXT NOT NULL,
    room_id TEXT NOT NULL,
    reads_scene INTEGER NOT NULL,
    reads_messages INTEGER NOT NULL,
    reads_positions INTEGER NOT NULL,
    runs_scaffold INTEGER NOT NULL,
    runs_neural INTEGER NOT NULL,
    draws INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_agent (
    kind,
    node_id,
    reader_id,
    room_id,
    reads_scene,
    reads_messages,
    reads_positions,
    runs_scaffold,
    runs_neural,
    draws,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    reader_id,
    room_id,
    reads_scene,
    reads_messages,
    reads_positions,
    runs_scaffold,
    runs_neural,
    draws,
    accepted,
    readable
FROM live_scaffold_agent
WHERE node_id = ?
  AND reader_id = ?
  AND room_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_agent table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_agent_no_update",
        """
        CREATE TRIGGER live_scaffold_agent_no_update
        BEFORE UPDATE ON live_scaffold_agent
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_agent_no_delete",
        """
        CREATE TRIGGER live_scaffold_agent_no_delete
        BEFORE DELETE ON live_scaffold_agent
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _OFF:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _agent_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    reader_id = _plain(accepted, "reader_id")
    room_id = _plain(accepted, "room_id")
    reads = tuple(_bit(accepted, field) for field in _TRUE)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        reader_id,
        room_id,
        reads[0],
        reads[1],
        reads[2],
        flags[0],
        flags[1],
        flags[2],
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:4]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_scaffold_agent(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    reader_id: object,
    room_id: object,
    reads_scene: object,
    reads_messages: object,
    reads_positions: object,
    runs_scaffold: object = False,
    runs_neural: object = False,
    draws: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted agent. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_agent(
        node_id=node_id,
        reader_id=reader_id,
        room_id=room_id,
        reads_scene=reads_scene,
        reads_messages=reads_messages,
        reads_positions=reads_positions,
        runs_scaffold=runs_scaffold,
        runs_neural=runs_neural,
        draws=draws,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _agent_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
