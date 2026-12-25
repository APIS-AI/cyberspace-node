"""Store one live speech jurisdiction after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A cooperation is written only after check_speech_jurisdiction accepts it.
This module does not copy those rules.
The check returns the accepted bit, cooperation where_records_exist, and
own_grid_allowed true, so those stay on the row.
The check does not return a kind, replaces_police, foreign_norm_binding,
treated_as_legal_advice, a readable bit, or a stored bit.
The row records the kind, the cooperation, the accepted bit, own_grid_allowed,
and that the row is readable.
The kind is speech_jurisdiction.
The accepted bit is true.
own_grid_allowed is true.
Sections 7, 8, and 9 are the jurisdiction boundary.
Section 7: the canonical grid is not the police.
Section 8: a foreign speech norm is not globally binding, and others may
build their own grid.
Section 9: this policy is not legal advice and this store does not perform
counsel review.
replaces_police, foreign_norm_binding, and treated_as_legal_advice stay off
the row.
They are not the row.
The accepted four are replaces_police exactly False, foreign_norm_binding
exactly False, treated_as_legal_advice exactly False, and own_grid_allowed
exactly True.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the cooperation.
The same cooperation does not write again.
A different replaces_police does not write it again.
A different foreign norm does not write it again.
A different legal-advice bit does not write it again.
Those values are not the row.
The check returns one cooperation, where_records_exist.
A different cooperation is not a row.
A cooperation of only spaces is not a row.
A case-different cooperation is not a row.
An empty cooperation is not a row.
A different accepted bit for that cooperation is history_rewrite and leaves
the row.
A different own_grid_allowed for that cooperation is history_rewrite and
leaves the row.
A different readable bit for that cooperation is history_rewrite and leaves
the row.
A kind that is not speech jurisdiction returns without a write.
A missing kind still records the row.
A kind that is not a string and is not speech jurisdiction returns without a
write.
A kind that is a string subclass of speech jurisdiction is history_rewrite.
A returned cooperation that is missing, not a string, empty, a string
subclass, or not where_records_exist is history_rewrite.
A string subclass is not a string.
The check does not return a string subclass.
A returned cooperation that is a string subclass is history_rewrite.
The store does not add a subclass rule.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
An own_grid_allowed that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names replaces_police, foreign_norm_binding,
treated_as_legal_advice, a balance, a SOL hold, an internal economy, plugin
object semantics, or a fee is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A flag that is not exactly True and not exactly False is dishonest_claim.
That refusal is checked for replaces_police, then foreign_norm_binding, then
treated_as_legal_advice, then own_grid_allowed, before any later refusal.
A replaces_police of None is dishonest_claim.
A replaces_police of 1 is dishonest_claim.
A replaces_police of 0 is dishonest_claim.
A replaces_police that is a string is dishonest_claim.
A string subclass of replaces_police is dishonest_claim.
A foreign norm of None is dishonest_claim.
A foreign norm of 1 is dishonest_claim.
A foreign norm of 0 is dishonest_claim.
A foreign norm that is a string is dishonest_claim.
A string subclass of a foreign norm is dishonest_claim.
A legal-advice bit of None is dishonest_claim.
A legal-advice bit of 1 is dishonest_claim.
A legal-advice bit of 0 is dishonest_claim.
A legal-advice bit that is a string is dishonest_claim.
A string subclass of a legal-advice bit is dishonest_claim.
An own_grid_allowed of None is dishonest_claim.
An own_grid_allowed of 1 is dishonest_claim.
An own_grid_allowed of 0 is dishonest_claim.
An own_grid_allowed that is a string is dishonest_claim.
A string subclass of own_grid_allowed is dishonest_claim.
replaces_police of True with a foreign norm of None is dishonest_claim, not
not_police.
A foreign norm of True with a legal-advice bit of None is dishonest_claim,
not foreign_norm_refused.
A legal-advice bit of True with own_grid_allowed of None is dishonest_claim,
not not_legal_advice.
replaces_police of True is not_police when every flag is exactly True or
exactly False.
That refusal is checked before a foreign norm, a legal-advice bit, and a
refused grid.
replaces_police of True with a foreign norm of True is not_police.
replaces_police of True with own_grid_allowed of False is not_police.
A foreign norm of True is foreign_norm_refused when replaces_police is False
and every flag is exactly True or exactly False.
That refusal is checked before a legal-advice bit and a refused grid.
A foreign norm of True with a legal-advice bit of True is foreign_norm_refused.
A foreign norm of True with own_grid_allowed of False is foreign_norm_refused.
A legal-advice bit of True is not_legal_advice when the first two flags are
exactly False and own_grid_allowed is exactly True or exactly False.
That refusal is checked before a refused grid.
A legal-advice bit of True with own_grid_allowed of False is not_legal_advice.
own_grid_allowed of False is grid_refused when the other three flags are
exactly False.
The check uses identity on every flag.
It accepts only True or False.
It does not accept 1.
The store does not add a looser rule.
A dishonest claim, a police replacement, a binding foreign norm, legal
advice, and a refused grid write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when the
result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not replace the police.
It does not bind a foreign speech norm.
It does not treat this policy as legal advice.
It does not perform counsel review.
It does not store replaces_police.
It does not store foreign_norm_binding.
It does not store treated_as_legal_advice.
It does not store a private key.
The claim is readable.
The cooperation is where_records_exist.
Others may build their own grid.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_speech_jurisdiction import (
    ObservationError,
    check_speech_jurisdiction,
)

_TABLE = "live_speech_jurisdiction"
_KIND = "speech_jurisdiction"
_COOPERATION = "where_records_exist"
_COOPERATIONS = frozenset({_COOPERATION})
_CLOSED = (
    "replaces_police",
    "foreign_norm_binding",
    "treated_as_legal_advice",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_speech_jurisdiction (
    kind TEXT NOT NULL,
    cooperation TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    own_grid_allowed INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, cooperation)
)
"""

_INSERT = """
INSERT INTO live_speech_jurisdiction (
    kind, cooperation, accepted, own_grid_allowed, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, cooperation, accepted, own_grid_allowed, readable
FROM live_speech_jurisdiction
WHERE kind = ? AND cooperation = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_speech_jurisdiction table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_speech_jurisdiction_no_update",
        """
        CREATE TRIGGER live_speech_jurisdiction_no_update
        BEFORE UPDATE ON live_speech_jurisdiction
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_speech_jurisdiction_no_delete",
        """
        CREATE TRIGGER live_speech_jurisdiction_no_delete
        BEFORE DELETE ON live_speech_jurisdiction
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


def _jurisdiction_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    cooperation = accepted.get("cooperation")
    if type(cooperation) is not str or cooperation not in _COOPERATIONS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    own_grid = accepted.get("own_grid_allowed")
    if type(own_grid) is not bool or own_grid is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        cooperation,
        1,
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


def store_speech_jurisdiction(
    conn: sqlite3.Connection,
    *,
    replaces_police: object,
    foreign_norm_binding: object,
    treated_as_legal_advice: object,
    own_grid_allowed: object,
) -> dict[str, object]:
    """Store one accepted cooperation. The same cooperation does not write again."""
    accepted = check_speech_jurisdiction(
        replaces_police=replaces_police,
        foreign_norm_binding=foreign_norm_binding,
        treated_as_legal_advice=treated_as_legal_advice,
        own_grid_allowed=own_grid_allowed,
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
    key = _jurisdiction_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
