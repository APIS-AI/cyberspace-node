"""Store one live plugin-lifecycle claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_lifecycle accepts it.
This module does not copy those rules.
The row records the kind, the event kind, that the plugin is not acting,
whether the event stops the plugin, whether the event only reduces it,
and that the row is readable.
The check returns the event kind, the acting bit, the stopped bit, and
the reduced bit, so those stay on the row.
A claim that the plugin keeps acting, a resubscribe without permission,
and an unsandboxed run stay off the row.
Uniqueness is the event kind.
The same event kind does not write again.
A false flag does not change the row.
A different event kind is another row.
A disable and a sandbox warning are two rows.
A permission revocation and a subscription end are two rows.
A bad event kind is not a row.
A plugin that keeps acting is not a row.
A resubscribe without permission is not a row.
An unsandboxed run is not a row.
A different acting bit for that event is history_rewrite and leaves the
row.
A different stopped bit for that event is history_rewrite and leaves the
row.
A different reduced bit for that event is history_rewrite and leaves the
row.
A different readable bit for that event is history_rewrite and leaves the
row.
A kind that is not plugin lifecycle returns without a write.
An event kind that is missing, not a string, empty, or not cataloged is
history_rewrite.
An acting bit that is missing, not a bool, or not false is history_rewrite.
A stopped bit that is missing, not a bool, or that does not match the
event is history_rewrite.
A reduced bit that is missing, not a bool, or that does not match the
event is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a plugin that keeps acting, a resubscribe without
permission, or an unsandboxed run is history_rewrite.
A bad event kind, a plugin that keeps acting, a resubscribe without
permission, an unsandboxed run, a dishonest flag, and a hold of SOL stay
off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not stop the plugin.
It does not resubscribe.
It does not run a process.
It does not read, write, or generate a private key.
The claim is readable.
The plugin is not acting.
A sandbox warning is reduced and is not stopped.
The other catalog events are stopped and are not reduced.
The catalog is plugin.on_disable, plugin.on_permission_revoked,
plugin.on_subscription_terminated, and plugin.on_sandbox_warning.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_lifecycle import (
    ObservationError,
    check_plugin_lifecycle,
)

_TABLE = "live_plugin_lifecycle"
_KIND = "plugin_lifecycle"
_EVENTS = (
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
)
_WARNING = "plugin.on_sandbox_warning"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "keeps_acting",
    "resubscribes_without_permission",
    "runs_unsandboxed",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_lifecycle (
    kind TEXT NOT NULL,
    event_kind TEXT NOT NULL,
    acting INTEGER NOT NULL,
    stopped INTEGER NOT NULL,
    reduced INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, event_kind)
)
"""

_INSERT = """
INSERT INTO live_plugin_lifecycle (
    kind, event_kind, acting, stopped, reduced, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, event_kind, acting, stopped, reduced, readable
FROM live_plugin_lifecycle
WHERE kind = ? AND event_kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_lifecycle table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_lifecycle_no_update",
        """
        CREATE TRIGGER live_plugin_lifecycle_no_update
        BEFORE UPDATE ON live_plugin_lifecycle
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_lifecycle_no_delete",
        """
        CREATE TRIGGER live_plugin_lifecycle_no_delete
        BEFORE DELETE ON live_plugin_lifecycle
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


def _lifecycle_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    event_kind = accepted.get("event_kind")
    if type(event_kind) is not str or event_kind not in _EVENTS:
        raise ObservationError("history_rewrite")
    acting = _bool_bit(accepted, "acting")
    if acting is not False:
        raise ObservationError("history_rewrite")
    stopped = _bool_bit(accepted, "stopped")
    reduced = _bool_bit(accepted, "reduced")
    if event_kind == _WARNING:
        if stopped is not False or reduced is not True:
            raise ObservationError("history_rewrite")
        stopped_bit = 0
        reduced_bit = 1
    else:
        if stopped is not True or reduced is not False:
            raise ObservationError("history_rewrite")
        stopped_bit = 1
        reduced_bit = 0
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        event_kind,
        0,
        stopped_bit,
        reduced_bit,
        1,
    )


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


def store_plugin_lifecycle(
    conn: sqlite3.Connection,
    *,
    event_kind: object,
    keeps_acting: object = False,
    resubscribes_without_permission: object = False,
    runs_unsandboxed: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same event does not write again."""
    accepted = check_plugin_lifecycle(
        event_kind=event_kind,
        keeps_acting=keeps_acting,
        resubscribes_without_permission=resubscribes_without_permission,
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
    key = _lifecycle_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
