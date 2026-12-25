"""Store one live registry-boundary claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_registry_boundary accepts it.
This module does not copy those rules.
The row records the kind, that the registry does not issue a login, that a
name is not proof, that the registry stands alone, and that the row is
readable.
The check returns those bits, so they stay on the row.
The session-token flag, the room-membership flag, the message flag, the
plugin flag, the world-location flag, the private-key flag, and the KLAW
flag stay off the row.
There is one accepted row.
The same claim does not write again.
A different login bit, name-is-proof bit, standalone bit, or readable bit
on that row is history_rewrite and leaves the row.
A kind that is not a registry boundary returns without a write.
A login bit that is missing, not a bool, or not false is history_rewrite.
A name-is-proof bit that is missing, not a bool, or not false is
history_rewrite.
A standalone bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that issues a session token, tracks a room, routes a message,
runs a plugin, tracks a world location, keeps a private key off the
client, treats a name as proof, or requires KLAW is history_rewrite.
A session token, a room membership, a routed message, a plugin, a world
location, a private key that is not local, a name used as proof, a
required KLAW, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not issue a login.
It does not read, write, or generate a private key.
The registry does not replace node login.
A name is not proof.
"""

from __future__ import annotations

import sqlite3

from sprawl_registry_boundary import (
    ObservationError,
    check_registry_boundary,
)

_TABLE = "live_registry_boundary"
_KIND = "registry_boundary"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "issues_session_token",
    "tracks_room_membership",
    "routes_messages",
    "runs_plugins",
    "tracks_world_location",
    "requires_klaw",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_registry_boundary (
    kind TEXT NOT NULL,
    issues_login INTEGER NOT NULL,
    names_are_proof INTEGER NOT NULL,
    standalone INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_registry_boundary (
    kind, issues_login, names_are_proof, standalone, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, issues_login, names_are_proof, standalone, readable
FROM live_registry_boundary
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_registry_boundary table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_registry_boundary_no_update",
        """
        CREATE TRIGGER live_registry_boundary_no_update
        BEFORE UPDATE ON live_registry_boundary
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_registry_boundary_no_delete",
        """
        CREATE TRIGGER live_registry_boundary_no_delete
        BEFORE DELETE ON live_registry_boundary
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


def _local_key(accepted: dict[str, object]) -> None:
    if "private_key_local" not in accepted:
        return
    if accepted["private_key_local"] is not True:
        raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _boundary_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    issues_login = _bool_bit(accepted, "issues_login")
    names_are_proof = _bool_bit(accepted, "names_are_proof")
    standalone = _bool_bit(accepted, "standalone")
    readable = _bool_bit(accepted, "readable")
    if issues_login is not False:
        raise ObservationError("history_rewrite")
    if names_are_proof is not False:
        raise ObservationError("history_rewrite")
    if standalone is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 0, 0, 1, 1)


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


def store_registry_boundary(
    conn: sqlite3.Connection,
    *,
    issues_session_token: object = False,
    tracks_room_membership: object = False,
    routes_messages: object = False,
    runs_plugins: object = False,
    tracks_world_location: object = False,
    private_key_local: object = True,
    names_are_proof: object = False,
    requires_klaw: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_registry_boundary(
        issues_session_token=issues_session_token,
        tracks_room_membership=tracks_room_membership,
        routes_messages=routes_messages,
        runs_plugins=runs_plugins,
        tracks_world_location=tracks_world_location,
        private_key_local=private_key_local,
        names_are_proof=names_are_proof,
        requires_klaw=requires_klaw,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    _local_key(accepted)
    key = _boundary_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
