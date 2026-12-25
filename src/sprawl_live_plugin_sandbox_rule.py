"""Store one live plugin-sandbox-rule claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_sandbox_rule accepts it.
This module does not copy those rules.
The row records the kind, the plugin id, whether it is sandboxed, that it
is available, the backend, and that the row is readable.
The check returns the plugin id, the sandboxed bit, the available bit, and
the backend, so those stay on the row.
The execution mode, the sandbox-ready bit, the core-code flag, the
sibling-storage flag, the outside-dir flag, the side-channel flag, and the
unsandboxed flag stay off the row.
Uniqueness is the plugin id and the sandboxed bit.
The same plugin id and the same sandboxed bit do not write again.
A false flag does not change the row.
A manifest that is ready and a manifest that is not ready are the same row.
A different plugin id is another row.
An executable plugin is another row from a manifest-only plugin.
An executable plugin that is not ready is not a row.
A different available bit for that pair is history_rewrite and leaves the
row.
A different backend for that pair is history_rewrite and leaves the row.
A different readable bit for that pair is history_rewrite and leaves the
row.
A kind that is not a plugin sandbox rule returns without a write.
A plugin id that is missing, not a string, or empty is history_rewrite.
A sandboxed bit that is missing or not a bool is history_rewrite.
An available bit that is missing, not a bool, or not true is
history_rewrite.
A backend that is missing, not a string, or not the backend for that
sandboxed bit is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names an execution mode, a sandbox-ready bit, a core edit, a
sibling read, an outside write, a side channel, or an unsandboxed run is
history_rewrite.
A bad plugin id, a bad mode, an executable plugin that is not ready, an
unsandboxed run, a core edit, a sibling read, an outside write, a side
channel, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not start a plugin and it does not start a sandbox.
It does not store a private key.
It does not read, write, or generate a private key.
An executable plugin names bubblewrap.
A manifest-only plugin names no backend.
An executable plugin does not run without a sandbox.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_sandbox_rule import (
    ObservationError,
    check_plugin_sandbox_rule,
)

_TABLE = "live_plugin_sandbox_rule"
_KIND = "plugin_sandbox_rule"
_EXECUTABLE = "bubblewrap"
_MANIFEST = "none"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "execution_mode",
    "sandbox_ready",
    "modifies_core",
    "reads_sibling",
    "writes_outside",
    "side_channel",
    "runs_unsandboxed",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_sandbox_rule (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    sandboxed INTEGER NOT NULL,
    available INTEGER NOT NULL,
    backend TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, plugin_id, sandboxed)
)
"""

_INSERT = """
INSERT INTO live_plugin_sandbox_rule (
    kind, plugin_id, sandboxed, available, backend, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, plugin_id, sandboxed, available, backend, readable
FROM live_plugin_sandbox_rule
WHERE kind = ? AND plugin_id = ? AND sandboxed = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_sandbox_rule table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_sandbox_rule_no_update",
        """
        CREATE TRIGGER live_plugin_sandbox_rule_no_update
        BEFORE UPDATE ON live_plugin_sandbox_rule
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_sandbox_rule_no_delete",
        """
        CREATE TRIGGER live_plugin_sandbox_rule_no_delete
        BEFORE DELETE ON live_plugin_sandbox_rule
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


def _rule_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    plugin_id = accepted.get("plugin_id")
    if type(plugin_id) is not str or plugin_id == "":
        raise ObservationError("history_rewrite")
    sandboxed = _bool_bit(accepted, "sandboxed")
    available = _bool_bit(accepted, "available")
    if available is not True:
        raise ObservationError("history_rewrite")
    backend = accepted.get("backend")
    if type(backend) is not str:
        raise ObservationError("history_rewrite")
    expected = _EXECUTABLE if sandboxed else _MANIFEST
    if backend != expected:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, plugin_id, 1 if sandboxed else 0, 1, backend, 1)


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


def store_plugin_sandbox_rule(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    execution_mode: object,
    sandbox_ready: object,
    modifies_core: object = False,
    reads_sibling: object = False,
    writes_outside: object = False,
    side_channel: object = False,
    runs_unsandboxed: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same plugin id and sandboxed bit do not write again."""
    accepted = check_plugin_sandbox_rule(
        plugin_id=plugin_id,
        execution_mode=execution_mode,
        sandbox_ready=sandbox_ready,
        modifies_core=modifies_core,
        reads_sibling=reads_sibling,
        writes_outside=writes_outside,
        side_channel=side_channel,
        runs_unsandboxed=runs_unsandboxed,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _rule_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
