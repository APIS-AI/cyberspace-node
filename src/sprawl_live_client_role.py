"""Store one live client-role claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_client_role accepts it.
This module does not copy those rules.
The row records the kind, that the client is not the world, that a direct
message is not a kernel verb, and that the row is readable.
The check returns the world bit and the kernel-message bit, so those stay
on the row.
The role, the shape, the one-renderer flag, the one-media flag, the
one-world flag, the one-economy flag, the one-object flag, the kernel
direct-message flag, and the private-key flag stay off the row.
There is one accepted row.
The same claim does not write again.
A client and an adapter are the same row.
A list shape that matches the accepted shape is the same row.
A different world bit, kernel-message bit, or readable bit on that row is
history_rewrite and leaves the row.
A kind that is not a client role returns without a write.
A world bit that is missing, not a bool, or not false is history_rewrite.
A kernel-message bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a role, a shape, one renderer, one media, one world,
one economy, one object, a kernel direct message, or a private key is
history_rewrite.
A bad role, a bad shape, one renderer, one media, one world, one economy,
one object, a kernel direct message, a private key, a dishonest flag, and
a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not store a private key.
It does not read, write, or generate a private key.
The client is not the world.
A direct message is not a kernel verb.
"""

from __future__ import annotations

import sqlite3

from sprawl_client_role import (
    ObservationError,
    check_client_role,
)

_TABLE = "live_client_role"
_KIND = "client_role"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "role",
    "shape",
    "assumes_one_renderer",
    "assumes_one_media",
    "assumes_one_world",
    "assumes_one_economy",
    "assumes_one_object",
    "dm_kernel",
    "includes_private_key",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_client_role (
    kind TEXT NOT NULL,
    is_world INTEGER NOT NULL,
    kernel_dm INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_client_role (
    kind, is_world, kernel_dm, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, is_world, kernel_dm, readable
FROM live_client_role
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_client_role table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_client_role_no_update",
        """
        CREATE TRIGGER live_client_role_no_update
        BEFORE UPDATE ON live_client_role
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_client_role_no_delete",
        """
        CREATE TRIGGER live_client_role_no_delete
        BEFORE DELETE ON live_client_role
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


def _role_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    is_world = _bool_bit(accepted, "is_world")
    kernel_dm = _bool_bit(accepted, "kernel_dm")
    readable = _bool_bit(accepted, "readable")
    if is_world is not False:
        raise ObservationError("history_rewrite")
    if kernel_dm is not False:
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


def store_client_role(
    conn: sqlite3.Connection,
    *,
    role: object,
    shape: object,
    assumes_one_renderer: object = False,
    assumes_one_media: object = False,
    assumes_one_world: object = False,
    assumes_one_economy: object = False,
    assumes_one_object: object = False,
    dm_kernel: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    includes_private_key: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_client_role(
        role=role,
        shape=shape,
        assumes_one_renderer=assumes_one_renderer,
        assumes_one_media=assumes_one_media,
        assumes_one_world=assumes_one_world,
        assumes_one_economy=assumes_one_economy,
        assumes_one_object=assumes_one_object,
        dm_kernel=dm_kernel,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        includes_private_key=includes_private_key,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _role_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
