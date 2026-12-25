"""Store one live plugin-envelope claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_plugin_envelope accepts it.
This module does not copy those rules.
The row records the kind, the envelope type, that the envelope is async
safe, that ghosting is not required, that the body is not stored, and that
the row is readable.
The check returns the envelope type, the async-safe bit, the ghosting bit,
and the body-stored bit, so those stay on the row.
The correlation, a request id, an event id, an opaque-body claim, predictive
ghosting, and a body dump stay off the row.
Uniqueness is the envelope type.
The same envelope type does not write again.
A false flag does not change the row.
A different correlation of that type is the same row.
A whitespace correlation of that type is the same row.
A different envelope type is another row.
A request and a response are two rows.
A response and an event are two rows.
A bad envelope type is not a row.
A bad correlation is not a row.
An exposed body is not a row.
Predictive ghosting is not a row.
A body dump is not a row.
A different async-safe bit for that type is history_rewrite and leaves the
row.
A different ghosting bit for that type is history_rewrite and leaves the
row.
A different body-stored bit for that type is history_rewrite and leaves the
row.
A different readable bit for that type is history_rewrite and leaves the
row.
A kind that is not plugin envelope returns without a write.
An envelope type that is missing, not a string, empty, or not cataloged is
history_rewrite.
An async-safe bit that is missing, not a bool, or not true is
history_rewrite.
A ghosting bit that is missing, not a bool, or not false is history_rewrite.
A body-stored bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a correlation, a request id, an event id, an opaque
body, predictive ghosting, or a body dump is history_rewrite.
A bad envelope type, a bad correlation, an exposed body, predictive
ghosting, a body dump, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not send the envelope.
It does not store the correlation.
It does not store the body.
It does not predict a ghost.
It does not read, write, or generate a private key.
The claim is readable.
The envelope is async safe.
Ghosting is not required.
The body is not stored.
The correlation is checked and dropped.
A request and a response correlate by request id.
An event correlates by event id.
That correlation stays off the row.
The catalog is request, response, and event.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_envelope import (
    ObservationError,
    check_plugin_envelope,
)

_TABLE = "live_plugin_envelope"
_KIND = "plugin_envelope"
_TYPES = ("request", "response", "event")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "correlation",
    "request_id",
    "event_id",
    "opaque_body",
    "predicts_ghost",
    "dumps_body",
    "body",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_envelope (
    kind TEXT NOT NULL,
    envelope_type TEXT NOT NULL,
    async_safe INTEGER NOT NULL,
    ghosting INTEGER NOT NULL,
    body_stored INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, envelope_type)
)
"""

_INSERT = """
INSERT INTO live_plugin_envelope (
    kind, envelope_type, async_safe, ghosting, body_stored, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, envelope_type, async_safe, ghosting, body_stored, readable
FROM live_plugin_envelope
WHERE kind = ? AND envelope_type = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_envelope table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_envelope_no_update",
        """
        CREATE TRIGGER live_plugin_envelope_no_update
        BEFORE UPDATE ON live_plugin_envelope
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_envelope_no_delete",
        """
        CREATE TRIGGER live_plugin_envelope_no_delete
        BEFORE DELETE ON live_plugin_envelope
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


def _envelope_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    envelope_type = accepted.get("envelope_type")
    if type(envelope_type) is not str or envelope_type not in _TYPES:
        raise ObservationError("history_rewrite")
    async_safe = _bool_bit(accepted, "async_safe")
    if async_safe is not True:
        raise ObservationError("history_rewrite")
    ghosting = _bool_bit(accepted, "ghosting")
    if ghosting is not False:
        raise ObservationError("history_rewrite")
    body_stored = _bool_bit(accepted, "body_stored")
    if body_stored is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        envelope_type,
        1,
        0,
        0,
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


def store_plugin_envelope(
    conn: sqlite3.Connection,
    *,
    envelope_type: object,
    correlation: object,
    opaque_body: object = True,
    predicts_ghost: object = False,
    dumps_body: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same envelope type does not write again."""
    accepted = check_plugin_envelope(
        envelope_type=envelope_type,
        correlation=correlation,
        opaque_body=opaque_body,
        predicts_ghost=predicts_ghost,
        dumps_body=dumps_body,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _envelope_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
