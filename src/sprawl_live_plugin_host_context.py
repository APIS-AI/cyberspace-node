"""Store one live plugin-host-context claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_host_context accepts it.
This module does not copy those rules.
The row records the kind, the plugin id, the execution mode, the trust tier,
that the claim is not authority, and that the row is readable.
The check returns the plugin id, the execution mode, the trust tier, and the
authority bit, so those stay on the row.
The plugin version, the sandbox backend, the sandbox status, the data
directory, the state database path, and a session leak stay off the row.
Uniqueness is the plugin id, the execution mode, and the trust tier.
The same plugin id, the same execution mode, and the same trust tier do not
write again.
A false flag does not change the row.
A different version of that triple is the same row.
A different data directory of that triple is the same row.
A different state database of that triple is the same row.
A manifest-only claim that names an operational sandbox and a manifest-only
claim that names an unavailable sandbox are the same row.
A different plugin id is another row.
A different execution mode is another row.
A different trust tier is another row.
An executable claim and a manifest-only claim are two rows.
A local dev claim, a self-hosted claim, and a distributable claim are three
rows.
A bad plugin id is not a row.
A bad version is not a row.
A bad mode is not a row.
A bad tier is not a row.
A bad sandbox is not a row.
An unavailable sandbox is not a row.
A bad directory is not a row.
A core directory is not a row.
A bad database is not a row.
A core database is not a row.
A session leak is not a row.
A different authority bit for that triple is history_rewrite and leaves the
row.
A different readable bit for that triple is history_rewrite and leaves the
row.
A kind that is not plugin host context returns without a write.
A plugin id that is missing, not a string, or empty is history_rewrite.
An execution mode that is missing, not a string, or not one of the two modes
is history_rewrite.
A trust tier that is missing, not a string, or not one of the three tiers is
history_rewrite.
An authority bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a plugin version, a sandbox backend, a sandbox status, a
data directory, a state database path, or a session leak is history_rewrite.
A bad plugin id, a bad version, a bad mode, a bad tier, a bad sandbox, an
unavailable sandbox, a bad directory, a core directory, a bad database, a
core database, a session leak, a dishonest flag, and a hold of SOL stay off
the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not read a plugin and it does not start a sandbox.
It does not open a database.
It does not store a session id.
It does not store a private key.
It does not read, write, or generate a private key.
The claim is readable and is not authority.
Executable context needs an operational bubblewrap sandbox.
A manifest-only claim names sandbox backend none.
Plugin data stays under the plugin data directory.
A core directory and node.sqlite are refused.
The result carries no session id and no private key.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_host_context import (
    ObservationError,
    check_plugin_host_context,
)

_TABLE = "live_plugin_host_context"
_KIND = "plugin_host_context"
_MODES = ("executable", "manifest_only")
_TIERS = ("local_dev", "self_hosted", "distributable")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "plugin_version",
    "sandbox_backend",
    "sandbox_status",
    "data_dir",
    "state_db_path",
    "leaks_session",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_host_context (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    execution_mode TEXT NOT NULL,
    trust_tier TEXT NOT NULL,
    authority INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, plugin_id, execution_mode, trust_tier)
)
"""

_INSERT = """
INSERT INTO live_plugin_host_context (
    kind, plugin_id, execution_mode, trust_tier, authority, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, plugin_id, execution_mode, trust_tier, authority, readable
FROM live_plugin_host_context
WHERE kind = ? AND plugin_id = ? AND execution_mode = ? AND trust_tier = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_host_context table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_host_context_no_update",
        """
        CREATE TRIGGER live_plugin_host_context_no_update
        BEFORE UPDATE ON live_plugin_host_context
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_host_context_no_delete",
        """
        CREATE TRIGGER live_plugin_host_context_no_delete
        BEFORE DELETE ON live_plugin_host_context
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


def _context_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    plugin_id = accepted.get("plugin_id")
    if type(plugin_id) is not str or plugin_id == "":
        raise ObservationError("history_rewrite")
    execution_mode = accepted.get("execution_mode")
    if type(execution_mode) is not str or execution_mode not in _MODES:
        raise ObservationError("history_rewrite")
    trust_tier = accepted.get("trust_tier")
    if type(trust_tier) is not str or trust_tier not in _TIERS:
        raise ObservationError("history_rewrite")
    authority = _bool_bit(accepted, "authority")
    if authority is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        plugin_id,
        execution_mode,
        trust_tier,
        0,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2], key[3])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_host_context(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    plugin_version: object,
    execution_mode: object,
    trust_tier: object,
    sandbox_backend: object,
    sandbox_status: object,
    data_dir: object,
    state_db_path: object,
    leaks_session: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same plugin, mode, and tier do not write again."""
    accepted = check_plugin_host_context(
        plugin_id=plugin_id,
        plugin_version=plugin_version,
        execution_mode=execution_mode,
        trust_tier=trust_tier,
        sandbox_backend=sandbox_backend,
        sandbox_status=sandbox_status,
        data_dir=data_dir,
        state_db_path=state_db_path,
        leaks_session=leaks_session,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _context_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
