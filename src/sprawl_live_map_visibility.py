"""Store one live map visibility after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A visibility is written only after check_map_visibility accepts it.
This module does not copy those rules.
The row records the kind, the node, the scope, and that the row is readable.
The check returns the node and the scope, so those stay on the row.
The scopes are all, group, and owner.
A group id stays off the row.
An owner id stays off the row.
The core does not render the map.
A renderer stays off the row.
Fog of war is not core.
Fog stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the node and the scope.
The same node and scope do not write again.
A different group id does not write again.
A different owner id does not write again.
A false flag does not change the row.
Those bits are not the row.
A node id of only spaces is stored as given.
An empty node is not a row.
A different node is another row.
A different scope is another row.
A different readable bit for that node and scope is history_rewrite and leaves the row.
A kind that is not map visibility returns without a write.
A node that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A scope that is missing, not a string, or not a member is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a group id, an owner id, a renderer, fog, a balance, or a
SOL hold is history_rewrite when that value is not false.
A missing renderer still records the row.
A missing fog still records the row.
A bad node, a bad scope, a missing group, a missing owner, a core renderer,
fog as core, and a dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not render the map.
It does not store a group id.
It does not store an owner id.
It does not store fog.
It does not store a private key.
The claim is readable.
The core does not render the map.
Fog is not core.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_map_visibility import (
    ObservationError,
    check_map_visibility,
)

_TABLE = "live_map_visibility"
_KIND = "map_visibility"
_SCOPES = (
    "all",
    "group",
    "owner",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "group_id",
    "owner_id",
    "core_renders",
    "fog_of_war",
    "renderer",
    "fog",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_map_visibility (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, node_id, scope)
)
"""

_INSERT = """
INSERT INTO live_map_visibility (
    kind, node_id, scope, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, node_id, scope, readable
FROM live_map_visibility
WHERE kind = ? AND node_id = ? AND scope = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_map_visibility table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_map_visibility_no_update",
        """
        CREATE TRIGGER live_map_visibility_no_update
        BEFORE UPDATE ON live_map_visibility
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_map_visibility_no_delete",
        """
        CREATE TRIGGER live_map_visibility_no_delete
        BEFORE DELETE ON live_map_visibility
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


def _node(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _scope(value: object) -> str:
    if type(value) is not str or value not in _SCOPES:
        raise ObservationError("history_rewrite")
    return value


def _visibility_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    node_id = _node(accepted.get("node_id"))
    scope = _scope(accepted.get("scope"))
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        node_id,
        scope,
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


def store_map_visibility(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    scope: object,
    group_id: object = None,
    owner_id: object = None,
    core_renders: object = False,
    fog_of_war: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one visibility. The same node and scope do not write again."""
    accepted = check_map_visibility(
        node_id=node_id,
        scope=scope,
        group_id=group_id,
        owner_id=owner_id,
        core_renders=core_renders,
        fog_of_war=fog_of_war,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _visibility_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
