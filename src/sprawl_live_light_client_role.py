"""Store one live light-client-role claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_light_client_role accepts it.
This module does not copy those rules.
The row records the kind, that the client is standalone, and that the
row is readable.
The check returns the standalone bit, so that stays on the row.
The runs-without-KLAW flag, the headless flag, the coupled flag, the
renders-world flag, the interprets-objects flag, the enforces-economy
flag, the simulates-physics flag, the registry-authority flag, the
invented-command flag, and the KLAW-replaces flag stay off the row.
There is one accepted row.
The same claim does not write again.
A different standalone bit or readable bit on that row is
history_rewrite and leaves the row.
A kind that is not a light client role returns without a write.
A standalone bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a KLAW requirement, a GUI requirement, a platform
coupling, a world render, object interpretation, economy enforcement,
physics, registry authority, an invented command, or a KLAW replacement
is history_rewrite.
A KLAW requirement, a GUI requirement, a platform coupling, a world
render, object interpretation, economy enforcement, physics, registry
authority, an invented command, a KLAW replacement, a dishonest flag,
and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not run a client and it does not render a world.
It does not store a private key.
It does not read, write, or generate a private key.
The light client runs without KLAW. It stays headless.
"""

from __future__ import annotations

import sqlite3

from sprawl_light_client_role import (
    ObservationError,
    check_light_client_role,
)

_TABLE = "live_light_client_role"
_KIND = "light_client_role"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "runs_without_klaw",
    "headless",
    "coupled_to_platform",
    "renders_world",
    "interprets_objects",
    "enforces_economy",
    "simulates_physics",
    "registry_authority",
    "invents_world_command",
    "klaw_replaces_client",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_light_client_role (
    kind TEXT NOT NULL,
    standalone INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_light_client_role (
    kind, standalone, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, standalone, readable
FROM live_light_client_role
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_light_client_role table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_light_client_role_no_update",
        """
        CREATE TRIGGER live_light_client_role_no_update
        BEFORE UPDATE ON live_light_client_role
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_light_client_role_no_delete",
        """
        CREATE TRIGGER live_light_client_role_no_delete
        BEFORE DELETE ON live_light_client_role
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
    standalone = _bool_bit(accepted, "standalone")
    readable = _bool_bit(accepted, "readable")
    if standalone is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 1, 1)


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


def store_light_client_role(
    conn: sqlite3.Connection,
    *,
    runs_without_klaw: object,
    headless: object,
    coupled_to_platform: object = False,
    renders_world: object = False,
    interprets_objects: object = False,
    enforces_economy: object = False,
    simulates_physics: object = False,
    registry_authority: object = False,
    invents_world_command: object = False,
    klaw_replaces_client: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_light_client_role(
        runs_without_klaw=runs_without_klaw,
        headless=headless,
        coupled_to_platform=coupled_to_platform,
        renders_world=renders_world,
        interprets_objects=interprets_objects,
        enforces_economy=enforces_economy,
        simulates_physics=simulates_physics,
        registry_authority=registry_authority,
        invents_world_command=invents_world_command,
        klaw_replaces_client=klaw_replaces_client,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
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
