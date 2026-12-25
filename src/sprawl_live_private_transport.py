"""Store one live private-transport claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_private_transport accepts it.
This module does not copy those rules.
The row records the kind, the traffic, that it carries no private mail,
and that the row is readable.
The check returns the traffic and the carries-private bit, so those stay
on the row.
The kernel-dm flag, the hold-mail flag, the frozen-surface flag, the
picked-format flag, the plaintext-wrap flag, the mark-consumed flag, the
plugin-starts-process flag, the core-dm-tool flag, and the default-dm-sub
flag stay off the row.
Uniqueness is the traffic.
The same traffic does not write again.
A false flag does not change the row.
A different traffic is another row.
Each public traffic is a row.
A direct message is not a row.
A different carries-private bit for that traffic is history_rewrite and
leaves the row.
A different readable bit for that traffic is history_rewrite and leaves
the row.
A kind that is not private transport returns without a write.
A traffic that is missing, not a string, or not one of the five public
kinds is history_rewrite.
A carries-private bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a kernel direct message, held mail, a frozen surface,
a picked format, a plaintext wrap, an unscoped consumed mark, a plugin
process, a core direct-message tool, or a default direct-message
subscription is history_rewrite.
A direct message, a whisper, private mail, a bad traffic, a kernel direct
message, held mail, a frozen surface, a picked format, a plaintext wrap,
an unscoped consumed mark, a plugin that starts a process, a core
direct-message tool, a default direct-message subscription, a dishonest
flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not carry a direct message and it does not hold mail.
It does not mark mail consumed.
It does not store a private key.
It does not read, write, or generate a private key.
Public traffic carries no private mail.
A direct message is not a kernel verb.
"""

from __future__ import annotations

import sqlite3

from sprawl_private_transport import (
    ObservationError,
    check_private_transport,
)

_TABLE = "live_private_transport"
_KIND = "private_transport"
_TRAFFIC = (
    "public_chat",
    "presence",
    "movement",
    "membership",
    "public_object",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "kernel_dm",
    "hold_mail",
    "frozen_surface",
    "picked_format",
    "plaintext_wrap",
    "mark_consumed",
    "plugin_starts_process",
    "core_dm_tool",
    "default_dm_sub",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_private_transport (
    kind TEXT NOT NULL,
    traffic TEXT NOT NULL,
    carries_private INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, traffic)
)
"""

_INSERT = """
INSERT INTO live_private_transport (
    kind, traffic, carries_private, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, traffic, carries_private, readable
FROM live_private_transport
WHERE kind = ? AND traffic = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_private_transport table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_private_transport_no_update",
        """
        CREATE TRIGGER live_private_transport_no_update
        BEFORE UPDATE ON live_private_transport
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_private_transport_no_delete",
        """
        CREATE TRIGGER live_private_transport_no_delete
        BEFORE DELETE ON live_private_transport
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


def _transport_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    traffic = accepted.get("traffic")
    if type(traffic) is not str or traffic not in _TRAFFIC:
        raise ObservationError("history_rewrite")
    carries = _bool_bit(accepted, "carries_private")
    if carries is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, traffic, 0, 1)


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


def store_private_transport(
    conn: sqlite3.Connection,
    *,
    traffic: object,
    kernel_dm: object = False,
    hold_mail: object = False,
    frozen_surface: object = False,
    picked_format: object = False,
    plaintext_wrap: object = False,
    mark_consumed: object = False,
    plugin_starts_process: object = False,
    core_dm_tool: object = False,
    default_dm_sub: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same traffic does not write again."""
    accepted = check_private_transport(
        traffic=traffic,
        kernel_dm=kernel_dm,
        hold_mail=hold_mail,
        frozen_surface=frozen_surface,
        picked_format=picked_format,
        plaintext_wrap=plaintext_wrap,
        mark_consumed=mark_consumed,
        plugin_starts_process=plugin_starts_process,
        core_dm_tool=core_dm_tool,
        default_dm_sub=default_dm_sub,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _transport_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
