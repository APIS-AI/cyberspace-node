"""Store one live network-group registry claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_network_group_registry accepts it.
This module does not copy those rules.
The row records the kind, that the group was not registered here, that
it does not govern roles, and that the row is readable.
The group id is on the check result and stays off the row.
The group key, the display name, the owner, the visibility, and the
metadata stay off the row.
A cross-node membership and role governance stay off the row.
The same claim does not write again.
A different registered bit, governs-roles bit, or readable bit on that
row is history_rewrite and leaves the row.
A kind that is not network group registry returns without a write.
A registered bit that is not false is history_rewrite.
A governs-roles bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A bad group, a bad group key, a bad name, a bad owner, a bad visibility,
bad metadata, a deferred cross-node membership, deferred role governance,
a private key, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not register a group.
It does not open a socket.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_network_group_registry import (
    ObservationError,
    check_network_group_registry,
)

_TABLE = "live_network_group_registry"
_KIND = "network_group_registry"
_QUIET = (
    "stored",
    "readable",
    "registered",
    "governs_roles",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_network_group_registry (
    kind TEXT NOT NULL,
    registered INTEGER NOT NULL,
    governs_roles INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_network_group_registry (
    kind, registered, governs_roles, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, registered, governs_roles, readable
FROM live_network_group_registry
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_network_group_registry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_network_group_registry_no_update",
        """
        CREATE TRIGGER live_network_group_registry_no_update
        BEFORE UPDATE ON live_network_group_registry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_network_group_registry_no_delete",
        """
        CREATE TRIGGER live_network_group_registry_no_delete
        BEFORE DELETE ON live_network_group_registry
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


def _storage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    registered = _bool_bit(accepted, "registered")
    governs_roles = _bool_bit(accepted, "governs_roles")
    readable = _bool_bit(accepted, "readable")
    if registered is not False:
        raise ObservationError("history_rewrite")
    if governs_roles is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 0, 0, 1)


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


def store_network_group_registry(
    conn: sqlite3.Connection,
    *,
    group_id: object,
    group_key: object,
    display_name: object,
    owner_identity_id: object,
    visibility: object,
    metadata: object,
    cross_node_membership: object = False,
    role_governance: object = False,
    includes_private_key: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_network_group_registry(
        group_id=group_id,
        group_key=group_key,
        display_name=display_name,
        owner_identity_id=owner_identity_id,
        visibility=visibility,
        metadata=metadata,
        cross_node_membership=cross_node_membership,
        role_governance=role_governance,
        includes_private_key=includes_private_key,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _storage_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
