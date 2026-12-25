"""Store one live vault payload after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A payload is written only after check_vault_payload accepts it.
This module does not copy those rules.
The row records the kind, the record, whether it is durable, that DRM stays
off, and that the row is readable.
The check returns the record, the durable bit, and the drm bit, so those stay
on the row.
The drm bit is false. Perfect DRM stays off.
The durable bit is the check's durable bit.
Only payload bytes may be not durable.
The record name stays on the row.
The bytes stay off the row.
A hot store, perfect DRM, and a lineage that routes SOL stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the record and the durable bit.
The same record and durable bit do not write again.
A false flag does not change the row.
A different record is another row.
A different durable bit is another row.
Payload bytes that are durable and payload bytes that are not durable are
different rows.
A different drm bit for that record and durable bit is history_rewrite and
leaves the row.
A different readable bit for that record and durable bit is history_rewrite
and leaves the row.
A kind that is not vault payload returns without a write.
A record that is missing, not a string, or not a member is history_rewrite.
A whitespace record is not a member.
A durable bit that is missing or not a bool is history_rewrite.
A drm bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a hot store, perfect DRM, a lineage that routes SOL, or a
SOL hold is history_rewrite.
A bad record, a record that is not durable, and a dishonest flag stay off the
row.
A hot store, perfect DRM, a lineage that routes SOL, a SOL hold, a written
balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not keep a payload hot forever.
It does not claim perfect DRM.
It does not route a lineage.
It does not store the bytes.
It does not store a private key.
The claim is readable.
The drm bit stays false.
Perfect DRM stays off.
An ownership claim, an inventory record, a payload reference, and payload
bytes are different rows.
Payload bytes that are not durable are their own row.
The other records stay durable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_vault_payload import (
    ObservationError,
    check_vault_payload,
)

_TABLE = "live_vault_payload"
_KIND = "vault_payload"
_RECORDS = (
    "ownership_claim",
    "inventory_record",
    "payload_reference",
    "payload_bytes",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "hot_forever",
    "perfect_drm",
    "lineage_routes_sol",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_vault_payload (
    kind TEXT NOT NULL,
    record TEXT NOT NULL,
    durable INTEGER NOT NULL,
    drm INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, record, durable)
)
"""

_INSERT = """
INSERT INTO live_vault_payload (
    kind, record, durable, drm, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, record, durable, drm, readable
FROM live_vault_payload
WHERE kind = ? AND record = ? AND durable = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_vault_payload table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_vault_payload_no_update",
        """
        CREATE TRIGGER live_vault_payload_no_update
        BEFORE UPDATE ON live_vault_payload
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_vault_payload_no_delete",
        """
        CREATE TRIGGER live_vault_payload_no_delete
        BEFORE DELETE ON live_vault_payload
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


def _member(
    accepted: dict[str, object],
    name: str,
    allowed: tuple[str, ...],
) -> str:
    value = accepted.get(name)
    if type(value) is not str or value not in allowed:
        raise ObservationError("history_rewrite")
    return value


def _payload_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    record = _member(accepted, "record", _RECORDS)
    durable = _bool_bit(accepted, "durable")
    drm = _bool_bit(accepted, "drm")
    if drm is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        record,
        1 if durable else 0,
        0,
        1,
    )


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


def store_vault_payload(
    conn: sqlite3.Connection,
    *,
    record: object,
    durable: object = True,
    hot_forever: object = False,
    perfect_drm: object = False,
    lineage_routes_sol: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one payload. The same record and durable bit do not write again."""
    accepted = check_vault_payload(
        record=record,
        durable=durable,
        hot_forever=hot_forever,
        perfect_drm=perfect_drm,
        lineage_routes_sol=lineage_routes_sol,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _payload_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
