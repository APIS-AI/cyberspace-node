"""Store one live plugin-boundary claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_boundary accepts it.
This module does not copy those rules.
The row records the kind, the plugin id, that it does not mutate the
kernel, and that the row is readable.
The check returns the plugin id and the mutates-kernel bit, so those stay
on the row.
The engine-surface flag, the core-schema flag, the persistence flag, the
hidden-enforcement flag, the envelope flag, the core-table flag, the
custom-route flag, the hardcoded-client flag, the private-transport flag,
and the kernel-proposal flag stay off the row.
Uniqueness is the plugin id.
The same plugin id does not write again.
A false flag does not change the row.
A different plugin id is another row.
A plugin that does not use the engine surface is not a row.
A different mutates-kernel bit for that plugin id is history_rewrite and
leaves the row.
A different readable bit for that plugin id is history_rewrite and leaves
the row.
A kind that is not plugin boundary returns without a write.
A plugin id that is missing, not a string, or empty is history_rewrite.
A mutates-kernel bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names the engine surface, a core schema edit, a persistence
edit, hidden enforcement, an envelope change, a core table, a custom
route, a hardcoded client, forced private transport, or a kernel proposal
is history_rewrite.
A bad plugin id, a surface that is not the engine, a core schema edit, a
persistence edit, hidden enforcement, an envelope change, a core table, a
custom route, a hardcoded client, forced private transport, a kernel
proposal, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not edit the kernel and it does not add a core table.
It does not install a plugin.
It does not store a private key.
It does not read, write, or generate a private key.
A normal plugin does not edit the kernel.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_boundary import (
    ObservationError,
    check_plugin_boundary,
)

_TABLE = "live_plugin_boundary"
_KIND = "plugin_boundary"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "uses_engine_surface",
    "edits_core_schema",
    "edits_persistence",
    "hidden_enforcement",
    "changes_envelope",
    "adds_core_table",
    "custom_route",
    "hardcoded_client",
    "forces_private_transport",
    "kernel_proposal",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_boundary (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    mutates_kernel INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_boundary (
    kind, plugin_id, mutates_kernel, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, plugin_id, mutates_kernel, readable
FROM live_plugin_boundary
WHERE kind = ? AND plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_boundary table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_boundary_no_update",
        """
        CREATE TRIGGER live_plugin_boundary_no_update
        BEFORE UPDATE ON live_plugin_boundary
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_boundary_no_delete",
        """
        CREATE TRIGGER live_plugin_boundary_no_delete
        BEFORE DELETE ON live_plugin_boundary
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


def _boundary_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    plugin_id = accepted.get("plugin_id")
    if type(plugin_id) is not str or plugin_id == "":
        raise ObservationError("history_rewrite")
    mutates = _bool_bit(accepted, "mutates_kernel")
    if mutates is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, plugin_id, 0, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_boundary(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    uses_engine_surface: object,
    edits_core_schema: object = False,
    edits_persistence: object = False,
    hidden_enforcement: object = False,
    changes_envelope: object = False,
    adds_core_table: object = False,
    custom_route: object = False,
    hardcoded_client: object = False,
    forces_private_transport: object = False,
    kernel_proposal: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same plugin id does not write again."""
    accepted = check_plugin_boundary(
        plugin_id=plugin_id,
        uses_engine_surface=uses_engine_surface,
        edits_core_schema=edits_core_schema,
        edits_persistence=edits_persistence,
        hidden_enforcement=hidden_enforcement,
        changes_envelope=changes_envelope,
        adds_core_table=adds_core_table,
        custom_route=custom_route,
        hardcoded_client=hardcoded_client,
        forces_private_transport=forces_private_transport,
        kernel_proposal=kernel_proposal,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _boundary_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
