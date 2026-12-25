"""Store one live object-registry claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_object_registry accepts it.
This module does not copy those rules.
The row records the kind, that the object was not registered here, that
it was not federated, that it was not interpreted, that the envelope
stays opaque, and that the row is readable.
The object id, the owner, the kind label, the state envelope, the
position, and the history pointer stay off the row.
The check does not return them.
The same claim does not write again.
A different registered bit, federated bit, interpreted bit, opaque bit,
or readable bit on that row is history_rewrite and leaves the row.
A kind that is not object registry returns without a write.
A registered bit that is not false is history_rewrite.
A federated bit that is not false is history_rewrite.
An interpreted bit that is not false is history_rewrite.
An opaque bit that is not true is history_rewrite.
A readable bit that is not true is history_rewrite.
A bad object, a bad owner, a bad kind, a bad envelope, a bad position,
a bad history pointer, an external interpretation, a deferred federation,
a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not register an object.
It does not parse the envelope.
It does not open a socket.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_object_registry import (
    ObservationError,
    check_object_registry,
)

_TABLE = "live_object_registry"
_KIND = "object_registry"
_QUIET = (
    "stored",
    "readable",
    "registered",
    "federated",
    "interpreted",
    "envelope_opaque",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_object_registry (
    kind TEXT NOT NULL,
    registered INTEGER NOT NULL,
    federated INTEGER NOT NULL,
    interpreted INTEGER NOT NULL,
    envelope_opaque INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_object_registry (
    kind, registered, federated, interpreted, envelope_opaque, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, registered, federated, interpreted, envelope_opaque, readable
FROM live_object_registry
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_object_registry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_object_registry_no_update",
        """
        CREATE TRIGGER live_object_registry_no_update
        BEFORE UPDATE ON live_object_registry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_object_registry_no_delete",
        """
        CREATE TRIGGER live_object_registry_no_delete
        BEFORE DELETE ON live_object_registry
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


def _storage_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    registered = _bool_bit(accepted, "registered")
    federated = _bool_bit(accepted, "federated")
    interpreted = _bool_bit(accepted, "interpreted")
    envelope_opaque = _bool_bit(accepted, "envelope_opaque")
    readable = _bool_bit(accepted, "readable")
    if registered is not False:
        raise ObservationError("history_rewrite")
    if federated is not False:
        raise ObservationError("history_rewrite")
    if interpreted is not False:
        raise ObservationError("history_rewrite")
    if envelope_opaque is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, 0, 0, 0, 1, 1)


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


def store_object_registry(
    conn: sqlite3.Connection,
    *,
    object_id: object,
    owner_identity_id: object,
    kind_label: object,
    state_envelope: object,
    position: object = None,
    history_pointer: object = None,
    interpret: object = False,
    federate: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same claim does not write again."""
    accepted = check_object_registry(
        object_id=object_id,
        owner_identity_id=owner_identity_id,
        kind_label=kind_label,
        state_envelope=state_envelope,
        position=position,
        history_pointer=history_pointer,
        interpret=interpret,
        federate=federate,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _storage_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
