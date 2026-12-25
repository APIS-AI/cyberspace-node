"""Store one live skeleton movement validation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An outcome is written only after check_skeleton_move_validation accepts it.
This module does not copy those rules.
The check returns the outcome and the accepted bit, so those stay on the row.
The check does not return a kind, a reason, a readable bit, or a stored bit.
The row records the kind, the outcome, the accepted bit, and that the row
is readable.
The kind is skeleton_move_validation.
The accepted bit is true.
Section 7.3 is the required validation.
The check returns a row only for an accepted outcome.
A refusal raises the outcome code and writes nothing.
The refusals are out of bounds, blocked geometry, a denied boundary,
an unusable portal, and a denied room.
A refusal needs a non-empty reason.
A missing or empty reason on a refusal is reason_missing.
An accepted outcome that carries a reason is reason_unexpected.
The reason stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the outcome.
The same outcome does not write again.
A different reason does not write again.
Those values are not the row.
The outcome on a row is accepted.
An outcome of only spaces is not a row.
A case-different outcome is not a row.
An empty outcome is not a row.
A different accepted bit for that outcome is history_rewrite and leaves
the row.
A different readable bit for that outcome is history_rewrite and leaves
the row.
A kind that is not skeleton move validation returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton move validation returns
without a write.
A kind that is a string subclass of skeleton move validation is
history_rewrite.
A returned outcome that is missing, not a string, empty, a string
subclass, or not accepted is history_rewrite.
A string subclass is not a string.
A string subclass of accepted passes the check as the plain outcome
accepted and records the row.
The subclass does not stay on the row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a reason, a balance, a SOL hold, an internal economy,
or plugin object semantics is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A missing reason still records the row when the check accepts the outcome.
An empty reason on an accepted outcome still records the row.
An empty outcome is outcome_missing.
A string subclass of an empty outcome is outcome_missing.
An outcome that is not accepted and not a refusal is outcome_unknown.
An outcome that is not a string is outcome_unknown.
The check refuses it.
It is not a row.
A bad outcome, a missing outcome, a refusal, a missing reason, and an
unexpected reason write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that an outcome is valid.
It does not move the participant.
It does not store a reason.
It does not store a private key.
The claim is readable.
The outcome is the section 7.3 accepted outcome.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_move_validation import (
    ObservationError,
    check_skeleton_move_validation,
)

_TABLE = "live_skeleton_move_validation"
_KIND = "skeleton_move_validation"
_OUTCOMES = frozenset({"accepted"})
_CLOSED = (
    "reason",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_move_validation (
    kind TEXT NOT NULL,
    outcome TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, outcome)
)
"""

_INSERT = """
INSERT INTO live_skeleton_move_validation (
    kind, outcome, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, outcome, accepted, readable
FROM live_skeleton_move_validation
WHERE kind = ? AND outcome = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_move_validation table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_move_validation_no_update",
        """
        CREATE TRIGGER live_skeleton_move_validation_no_update
        BEFORE UPDATE ON live_skeleton_move_validation
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_move_validation_no_delete",
        """
        CREATE TRIGGER live_skeleton_move_validation_no_delete
        BEFORE DELETE ON live_skeleton_move_validation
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _validation_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    outcome = accepted.get("outcome")
    if type(outcome) is not str or outcome not in _OUTCOMES:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        outcome,
        1,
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
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_skeleton_move_validation(
    conn: sqlite3.Connection,
    *,
    outcome: object,
    reason: object = None,
) -> dict[str, object]:
    """Store one accepted outcome. The same outcome does not write again."""
    accepted = check_skeleton_move_validation(outcome=outcome, reason=reason)
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _validation_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
