"""Store one live plugin-intercom claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_intercom accepts it.
This module does not copy those rules.
The row records the kind, the plugin id, the peer plugin id, the surface,
that the path is not a kernel promotion, and that the row is readable.
The check returns the plugin id, the peer plugin id, the surface, and the
kernel bit, so those stay on the row.
A sibling sqlite read, a sibling config read, a private import, and a
private filesystem stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the plugin id, the peer plugin id, and the surface.
The same path does not write again.
A false flag does not change the row.
A true SOL flag does not change the row.
A different surface of that pair is another row.
A different peer is another row.
A swapped pair is another row.
A bad peer is not a row.
A bad surface is not a row.
A sibling sqlite read is not a row.
A sibling config read is not a row.
A private import is not a row.
A private filesystem is not a row.
A different kernel bit for that path is history_rewrite and leaves the
row.
A different readable bit for that path is history_rewrite and leaves the
row.
A kind that is not plugin intercom returns without a write.
A plugin id that is missing, not a string, or empty is history_rewrite.
A peer plugin id that is missing, not a string, or empty is
history_rewrite.
A peer that is the same plugin is history_rewrite.
A surface that is missing, not a string, empty, or not cataloged is
history_rewrite.
A kernel bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a sibling sqlite read, a sibling config read, a
private import, a private filesystem, or a SOL hold is history_rewrite.
A bad peer, a bad surface, a sibling read, a private import, a private
filesystem, and a dishonest flag stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not read a sibling database.
It does not read a sibling config.
It does not import a private module.
It does not touch a private filesystem.
It does not promote a surface into the kernel.
It does not read, write, or generate a private key.
The claim is readable.
The kernel bit stays false.
Plugins meet on a declared engine surface.
A new shared surface is a kernel promotion and is not a row.
The catalog is objects, channels, messages, manifests, and controls.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_intercom import (
    PluginIntercomError,
    check_plugin_intercom,
)

_TABLE = "live_plugin_intercom"
_KIND = "plugin_intercom"
_SURFACES = ("objects", "channels", "messages", "manifests", "controls")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "reads_sqlite",
    "reads_config",
    "imports_private",
    "private_fs",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_intercom (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    peer_plugin_id TEXT NOT NULL,
    surface TEXT NOT NULL,
    kernel INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, plugin_id, peer_plugin_id, surface)
)
"""

_INSERT = """
INSERT INTO live_plugin_intercom (
    kind, plugin_id, peer_plugin_id, surface, kernel, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, plugin_id, peer_plugin_id, surface, kernel, readable
FROM live_plugin_intercom
WHERE kind = ? AND plugin_id = ? AND peer_plugin_id = ? AND surface = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_intercom table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_intercom_no_update",
        """
        CREATE TRIGGER live_plugin_intercom_no_update
        BEFORE UPDATE ON live_plugin_intercom
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_intercom_no_delete",
        """
        CREATE TRIGGER live_plugin_intercom_no_delete
        BEFORE DELETE ON live_plugin_intercom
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
            raise PluginIntercomError("history_rewrite")


def _text(accepted: dict[str, object], name: str) -> str:
    value = accepted.get(name)
    if type(value) is not str or value == "":
        raise PluginIntercomError("history_rewrite")
    return value


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise PluginIntercomError("history_rewrite")
    return value


def _intercom_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise PluginIntercomError("history_rewrite")
    plugin_id = _text(accepted, "plugin_id")
    peer_plugin_id = _text(accepted, "peer_plugin_id")
    if plugin_id == peer_plugin_id:
        raise PluginIntercomError("history_rewrite")
    surface = accepted.get("surface")
    if type(surface) is not str or surface not in _SURFACES:
        raise PluginIntercomError("history_rewrite")
    kernel = _bool_bit(accepted, "kernel")
    if kernel is not False:
        raise PluginIntercomError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise PluginIntercomError("history_rewrite")
    return (
        kind,
        plugin_id,
        peer_plugin_id,
        surface,
        0,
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
        (key[0], key[1], key[2], key[3]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_intercom(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    peer_plugin_id: object,
    surface: object,
    reads_sqlite: object = False,
    reads_config: object = False,
    imports_private: object = False,
    private_fs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same path does not write again."""
    accepted = check_plugin_intercom(
        plugin_id=plugin_id,
        peer_plugin_id=peer_plugin_id,
        surface=surface,
        reads_sqlite=reads_sqlite,
        reads_config=reads_config,
        imports_private=imports_private,
        private_fs=private_fs,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise PluginIntercomError("history_rewrite")
    _no_balance(accepted)
    key = _intercom_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise PluginIntercomError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
