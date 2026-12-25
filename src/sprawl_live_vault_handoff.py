"""Store one live vault handoff after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A handoff is written only after check_vault_handoff accepts it.
This module does not copy those rules.
The row records the kind, the owner, the vault, the world, the delegation,
that ownership stays, that the home stays, and that the row is readable.
The check returns the owner, the vault, the world, the delegation, the
ownership bit, and the home bit, so those stay on the row.
The ownership bit is true. Ownership stays.
The home bit is true. The home stays.
The delegation is possession, custody, control, or payload_access.
An ownership move and a home move stay off the row.
A session end and a kept local state stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the owner, the vault, the world, and the delegation.
The same owner, vault, world, and delegation do not write again.
A false flag does not change the row.
A session that ended does not change the row.
A kept local state while the session is live does not change the row.
A whitespace owner is its own row.
A whitespace vault is its own row.
A whitespace world is its own row.
A different owner is another row.
A different vault is another row.
A different world is another row.
A different delegation is another row.
A different ownership bit for that owner, vault, world, and delegation
is history_rewrite and leaves the row.
A different home bit for that owner, vault, world, and delegation is
history_rewrite and leaves the row.
A different readable bit for that owner, vault, world, and delegation
is history_rewrite and leaves the row.
A kind that is not vault handoff returns without a write.
An owner that is missing, not a string, or empty is history_rewrite.
A vault that is missing, not a string, or empty is history_rewrite.
A world that is missing, not a string, or empty is history_rewrite.
A delegation that is missing, not a string, empty, or not cataloged is
history_rewrite.
An ownership bit that is missing, not a bool, or not true is
history_rewrite.
A home bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an ownership move, a home move, a session end, a
kept local state, or a SOL hold is history_rewrite.
A bad owner, a bad vault, a bad world, a bad delegation, and a dishonest
flag stay off the row.
An ownership move, a home move, a kept local state after the session
ended, a SOL hold, a written balance, and a routed balance stay off the
row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not move ownership.
It does not move the home.
It does not keep local state after the session ended.
It does not read, write, or generate a private key.
The claim is readable.
The ownership bit stays true.
The home bit stays true.
Ownership stays.
The home stays.
The catalog is possession, custody, control, and payload_access.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_vault_handoff import (
    ObservationError,
    check_vault_handoff,
)

_TABLE = "live_vault_handoff"
_KIND = "vault_handoff"
_DELEGATED = ("possession", "custody", "control", "payload_access")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "ownership_moves",
    "home_moves",
    "session_ended",
    "local_state_kept",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_vault_handoff (
    kind TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    vault_id TEXT NOT NULL,
    world_id TEXT NOT NULL,
    delegated TEXT NOT NULL,
    ownership_stays INTEGER NOT NULL,
    home_stays INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, owner_id, vault_id, world_id, delegated)
)
"""

_INSERT = """
INSERT INTO live_vault_handoff (
    kind, owner_id, vault_id, world_id, delegated,
    ownership_stays, home_stays, readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, owner_id, vault_id, world_id, delegated,
       ownership_stays, home_stays, readable
FROM live_vault_handoff
WHERE kind = ? AND owner_id = ? AND vault_id = ? AND world_id = ?
  AND delegated = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_vault_handoff table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_vault_handoff_no_update",
        """
        CREATE TRIGGER live_vault_handoff_no_update
        BEFORE UPDATE ON live_vault_handoff
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_vault_handoff_no_delete",
        """
        CREATE TRIGGER live_vault_handoff_no_delete
        BEFORE DELETE ON live_vault_handoff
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


def _handoff_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    owner_id = accepted.get("owner_id")
    if type(owner_id) is not str or owner_id == "":
        raise ObservationError("history_rewrite")
    vault_id = accepted.get("vault_id")
    if type(vault_id) is not str or vault_id == "":
        raise ObservationError("history_rewrite")
    world_id = accepted.get("world_id")
    if type(world_id) is not str or world_id == "":
        raise ObservationError("history_rewrite")
    delegated = accepted.get("delegated")
    if type(delegated) is not str or delegated not in _DELEGATED:
        raise ObservationError("history_rewrite")
    ownership_stays = _bool_bit(accepted, "ownership_stays")
    if ownership_stays is not True:
        raise ObservationError("history_rewrite")
    home_stays = _bool_bit(accepted, "home_stays")
    if home_stays is not True:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        owner_id,
        vault_id,
        world_id,
        delegated,
        1,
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
        (key[0], key[1], key[2], key[3], key[4]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_vault_handoff(
    conn: sqlite3.Connection,
    *,
    owner_id: object,
    vault_id: object,
    world_id: object,
    delegated: object = "possession",
    session_ended: object = False,
    local_state_kept: object = False,
    ownership_moves: object = False,
    home_moves: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one handoff. The same owner, vault, world, and delegation do not write again."""
    accepted = check_vault_handoff(
        owner_id=owner_id,
        vault_id=vault_id,
        world_id=world_id,
        delegated=delegated,
        session_ended=session_ended,
        local_state_kept=local_state_kept,
        ownership_moves=ownership_moves,
        home_moves=home_moves,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _handoff_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
