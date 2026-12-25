"""Store one live vault topology after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A topology is written only after check_vault_topology accepts it.
This module does not copy those rules.
The row records the kind, the deployment, whether the roles share a process,
that the roles stay distinct, and that the row is readable.
The check returns the deployment, the same-process bit, and the distinct bit,
so those stay on the row.
The distinct bit is true. The roles stay distinct.
The same-process bit is the check's same-process bit.
Collapsed roles and a world that redefines authority stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the deployment and the same-process bit.
The same deployment and same-process bit do not write again.
A false flag does not change the row.
A whitespace deployment is its own row.
A different deployment is another row.
A different same-process bit is another row.
Separate processes and the same process are different rows.
A different distinct bit for that deployment and same-process bit is
history_rewrite and leaves the row.
A different readable bit for that deployment and same-process bit is
history_rewrite and leaves the row.
A kind that is not vault topology returns without a write.
A deployment that is missing, not a string, or empty is history_rewrite.
A same-process bit that is missing or not a bool is history_rewrite.
A distinct bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names collapsed roles, a world that redefines authority, or a
SOL hold is history_rewrite.
A bad deployment, collapsed roles, and a dishonest flag stay off the row.
A world that redefines authority, a SOL hold, a written balance, and a routed
balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not collapse the roles.
It does not let the world redefine authority.
It does not store a private key.
The claim is readable.
The distinct bit stays true.
The roles stay distinct.
Separate processes and the same process are different rows.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_vault_topology import (
    ObservationError,
    check_vault_topology,
)

_TABLE = "live_vault_topology"
_KIND = "vault_topology"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "world_redefines_authority",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_vault_topology (
    kind TEXT NOT NULL,
    deployment_id TEXT NOT NULL,
    same_process INTEGER NOT NULL,
    "distinct" INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, deployment_id, same_process)
)
"""

_INSERT = """
INSERT INTO live_vault_topology (
    kind, deployment_id, same_process, "distinct", readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, deployment_id, same_process, "distinct", readable
FROM live_vault_topology
WHERE kind = ? AND deployment_id = ? AND same_process = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_vault_topology table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_vault_topology_no_update",
        """
        CREATE TRIGGER live_vault_topology_no_update
        BEFORE UPDATE ON live_vault_topology
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_vault_topology_no_delete",
        """
        CREATE TRIGGER live_vault_topology_no_delete
        BEFORE DELETE ON live_vault_topology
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
    if "roles_distinct" in accepted and accepted["roles_distinct"] is not True:
        raise ObservationError("history_rewrite")
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _topology_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    deployment_id = accepted.get("deployment_id")
    if type(deployment_id) is not str or deployment_id == "":
        raise ObservationError("history_rewrite")
    same_process = _bool_bit(accepted, "same_process")
    distinct = _bool_bit(accepted, "distinct")
    if distinct is not True:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        deployment_id,
        1 if same_process else 0,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_vault_topology(
    conn: sqlite3.Connection,
    *,
    deployment_id: object,
    same_process: object = False,
    roles_distinct: object = True,
    world_redefines_authority: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one topology. The same deployment and process bit do not write again."""
    accepted = check_vault_topology(
        deployment_id=deployment_id,
        same_process=same_process,
        roles_distinct=roles_distinct,
        world_redefines_authority=world_redefines_authority,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _topology_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
