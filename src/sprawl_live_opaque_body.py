"""Store one live opaque body after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An opaque body is written only after check_opaque_body accepts it.
This module does not copy those rules.
The row records that the body is opaque and that fields are preserved.
A limited reason is recorded only when the check limited interpretation
to auth, routing, registry, or lock.
An empty reason is a body that was not interpreted.
The body stays off the row.
The same reason does not write again.
A different reason keeps its own row.
A different opaque bit, fields bit, or readable bit on that row
is history_rewrite and leaves the row.
A reason outside those four, or a limit that does not match it,
is history_rewrite and leaves the row.
Dropping a field, a fatal unknown kind, a renderer, raw media,
and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not print a body.
"""

from __future__ import annotations

import sqlite3

from sprawl_envelope_body import ObservationError, check_opaque_body

_TABLE = "live_opaque_body"
_REASONS = frozenset({"auth", "routing", "registry", "lock"})
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "opaque",
    "fields_preserved",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_opaque_body (
    reason TEXT NOT NULL,
    opaque INTEGER NOT NULL,
    fields_preserved INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (reason)
)
"""

_INSERT = """
INSERT INTO live_opaque_body (
    reason, opaque, fields_preserved, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT reason, opaque, fields_preserved, readable
FROM live_opaque_body
WHERE reason = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_opaque_body table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_opaque_body_no_update",
        """
        CREATE TRIGGER live_opaque_body_no_update
        BEFORE UPDATE ON live_opaque_body
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_opaque_body_no_delete",
        """
        CREATE TRIGGER live_opaque_body_no_delete
        BEFORE DELETE ON live_opaque_body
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


def _reason(accepted: dict[str, object]) -> str:
    has_reason = "reason" in accepted
    has_limit = "limited_to" in accepted
    if not has_reason and not has_limit:
        return ""
    reason = accepted.get("reason")
    limited = accepted.get("limited_to")
    if type(reason) is not str or reason not in _REASONS or limited != reason:
        raise ObservationError("history_rewrite")
    return reason


def _body_key(accepted: dict[str, object], reason: str) -> tuple[object, ...]:
    flags = []
    for name in ("opaque", "fields_preserved", "readable"):
        value = accepted.get(name)
        if type(value) is not bool:
            raise ObservationError("history_rewrite")
        flags.append(1 if value else 0)
    return (reason, *flags)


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


def store_opaque_body(
    conn: sqlite3.Connection,
    *,
    interpreted: object = False,
    reason: object = None,
    unknown_field_dropped: object = False,
    unknown_kind_fatal: object = False,
    names_renderer: object = False,
    names_media: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one opaque body. The same reason does not write again."""
    accepted = check_opaque_body(
        interpreted=interpreted,
        reason=reason,
        unknown_field_dropped=unknown_field_dropped,
        unknown_kind_fatal=unknown_kind_fatal,
        names_renderer=names_renderer,
        names_media=names_media,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "opaque_body" or not _quiet(accepted):
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["opaque"] is not True
        or accepted["fields_preserved"] is not True
    ):
        raise ObservationError("history_rewrite")
    key = _body_key(accepted, _reason(accepted))
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
