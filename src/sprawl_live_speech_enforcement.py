"""Store one live speech enforcement after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A conduct is written only after check_speech_enforcement accepts it.
This module does not copy those rules.
The check returns the conduct and the accepted bit, so those stay on the row.
The check does not return a kind, a readable bit, or a stored bit.
The row records the kind, the conduct, the accepted bit, and that the row is
readable.
The kind is speech_enforcement.
The accepted bit is true.
Section 3 is the enforcement boundary.
Canonical enforcement stays narrow.
The grid is not a culture police force.
Mere offense is not enforcement.
A conduct is true_threat, unlawful_incitement, fraud, coercion,
impersonation, trust_surface_abuse, infrastructure_attack,
illegal_trafficking, or other_unlawful.
Mere offense and culture police are not the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the conduct.
The same conduct does not write again.
A different conduct is another row.
A conduct of only spaces is not a row.
A case-different conduct is not a row.
An empty conduct is not a row.
A different accepted bit for that conduct is history_rewrite and leaves
the row.
A different readable bit for that conduct is history_rewrite and leaves
the row.
A kind that is not speech enforcement returns without a write.
A missing kind still records the row.
A kind that is not a string and is not speech enforcement returns without a
write.
A kind that is a string subclass of speech enforcement is history_rewrite.
A returned conduct that is missing, not a string, empty, a string subclass,
or not one of the nine is history_rewrite.
A string subclass is not a string.
A string subclass of a conduct does not pass the check.
It is conduct_missing.
The check does not return a string subclass.
A returned conduct that is a string subclass is history_rewrite.
The store does not add a subclass rule.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, an internal economy, plugin
object semantics, or a fee is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A conduct that is not a string or is empty is conduct_missing.
That refusal is checked before not_enforcement.
A string subclass of a conduct is conduct_missing.
A string subclass of mere_offense is conduct_missing.
A string subclass of culture_police is conduct_missing.
An empty conduct is conduct_missing.
mere_offense is not_enforcement.
culture_police is not_enforcement.
That refusal is checked after the conduct is a non-empty string and before
the accepted set.
A conduct of only spaces is conduct_unknown.
A case-different conduct is conduct_unknown.
A case-different mere_offense is conduct_unknown.
A trailing space on an accepted conduct is conduct_unknown.
A trailing space on mere_offense is conduct_unknown.
Any other conduct is conduct_unknown.
The check uses type identity on the conduct.
It does not accept a string subclass.
The store does not add a looser rule.
A missing conduct, a conduct that is not enforcement, and an unknown conduct
write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not enforce.
It does not punish mere offense.
It does not act as a culture police force.
It does not store a private key.
The claim is readable.
The conduct is one section 3 conduct the check returned.
Mere offense is not enforcement.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_speech_enforcement import (
    ObservationError,
    check_speech_enforcement,
)

_TABLE = "live_speech_enforcement"
_KIND = "speech_enforcement"
_CONDUCTS = frozenset(
    {
        "true_threat",
        "unlawful_incitement",
        "fraud",
        "coercion",
        "impersonation",
        "trust_surface_abuse",
        "infrastructure_attack",
        "illegal_trafficking",
        "other_unlawful",
    }
)
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_speech_enforcement (
    kind TEXT NOT NULL,
    conduct TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, conduct)
)
"""

_INSERT = """
INSERT INTO live_speech_enforcement (
    kind, conduct, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, conduct, accepted, readable
FROM live_speech_enforcement
WHERE kind = ? AND conduct = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_speech_enforcement table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_speech_enforcement_no_update",
        """
        CREATE TRIGGER live_speech_enforcement_no_update
        BEFORE UPDATE ON live_speech_enforcement
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_speech_enforcement_no_delete",
        """
        CREATE TRIGGER live_speech_enforcement_no_delete
        BEFORE DELETE ON live_speech_enforcement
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


def _enforcement_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    conduct = accepted.get("conduct")
    if type(conduct) is not str or conduct not in _CONDUCTS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        conduct,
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


def store_speech_enforcement(
    conn: sqlite3.Connection,
    *,
    conduct: object,
) -> dict[str, object]:
    """Store one accepted conduct. The same conduct does not write again."""
    accepted = check_speech_enforcement(
        conduct=conduct,
    )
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
    key = _enforcement_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
