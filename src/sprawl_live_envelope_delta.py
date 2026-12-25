"""Store one live envelope delta after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An envelope delta is written only after check_envelope_delta_fields accepts it.
This module does not copy those rules.
The row records that the delta is not applied.
Authoritative is recorded only when the check set it.
An empty authoritative is a delta that did not set it.
Ordered is recorded only when the fields are out of order.
An empty ordered is a delta that stayed in order.
The sequence, the prior sequence, the base ref, the confidence,
and the deadlines stay off the row.
The same authoritative value and ordered value do not write again.
A different authoritative value keeps its own row.
A different ordered value keeps its own row.
A different applied bit or readable bit on that row is history_rewrite
and leaves the row.
An authoritative value that is not a bool, or an ordered value other
than false, is history_rewrite and leaves the row.
A ghost treated as truth, a blind apply, a renderer, raw media,
and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not print a sequence.
"""

from __future__ import annotations

import sqlite3

from sprawl_envelope_delta_fields import (
    ObservationError,
    check_envelope_delta_fields,
)

_TABLE = "live_envelope_delta"
_QUIET = (
    "stored",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "readable",
    "applied",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_envelope_delta (
    authoritative TEXT NOT NULL,
    ordered TEXT NOT NULL,
    applied INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (authoritative, ordered)
)
"""

_INSERT = """
INSERT INTO live_envelope_delta (
    authoritative, ordered, applied, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT authoritative, ordered, applied, readable
FROM live_envelope_delta
WHERE authoritative = ? AND ordered = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_envelope_delta table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_envelope_delta_no_update",
        """
        CREATE TRIGGER live_envelope_delta_no_update
        BEFORE UPDATE ON live_envelope_delta
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_envelope_delta_no_delete",
        """
        CREATE TRIGGER live_envelope_delta_no_delete
        BEFORE DELETE ON live_envelope_delta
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


def _authoritative(accepted: dict[str, object]) -> str:
    if "authoritative" not in accepted:
        return ""
    value = accepted.get("authoritative")
    if value is True:
        return "1"
    if value is False:
        return "0"
    raise ObservationError("history_rewrite")


def _ordered(accepted: dict[str, object]) -> str:
    if "ordered" not in accepted:
        return ""
    value = accepted.get("ordered")
    if value is False:
        return "0"
    raise ObservationError("history_rewrite")


def _delta_key(accepted: dict[str, object]) -> tuple[object, ...]:
    flags = []
    for name in ("applied", "readable"):
        value = accepted.get(name)
        if type(value) is not bool:
            raise ObservationError("history_rewrite")
        flags.append(1 if value else 0)
    return (_authoritative(accepted), _ordered(accepted), *flags)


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


def store_envelope_delta(
    conn: sqlite3.Connection,
    *,
    sequence_id: object = None,
    prior_sequence_id: object = None,
    base_state_ref: object = None,
    authoritative: object = None,
    confidence: object = None,
    stale_after: object = None,
    fault_after: object = None,
    ghost: object = False,
    out_of_order: object = False,
    applied_blind: object = False,
    names_renderer: object = False,
    names_media: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one envelope delta. The same authoritative and ordered values do not write again."""
    accepted = check_envelope_delta_fields(
        sequence_id=sequence_id,
        prior_sequence_id=prior_sequence_id,
        base_state_ref=base_state_ref,
        authoritative=authoritative,
        confidence=confidence,
        stale_after=stale_after,
        fault_after=fault_after,
        ghost=ghost,
        out_of_order=out_of_order,
        applied_blind=applied_blind,
        names_renderer=names_renderer,
        names_media=names_media,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != "envelope_delta_fields" or not _quiet(accepted):
        return accepted
    if (
        accepted["stored"] is not False
        or accepted["holds_sol"] is not False
        or accepted["writes_balance"] is not False
        or accepted["routes_sol"] is not False
        or accepted["readable"] is not True
        or accepted["applied"] is not False
    ):
        raise ObservationError("history_rewrite")
    key = _delta_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
