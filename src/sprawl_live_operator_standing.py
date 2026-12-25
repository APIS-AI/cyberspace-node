"""Store one live operator standing after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A scope is written only after check_operator_standing accepts it.
This module does not copy those rules.
The check returns the accepted bit, the scope, and the standing, so those
stay on the row.
The check does not return a kind, subject_to_terms, a readable bit, or a
stored bit.
The row records the kind, the scope, the accepted bit, the standing, and
that the row is readable.
The kind is operator_standing.
The accepted bit is true.
Sections 1, 2, and 7 are operator standing.
An operator controls their own node.
Canonical participation is conditional.
These terms do not control a private off-grid node, a private fork, or a
non-canonical client.
This store does not suspend, delist, or ban.
A scope is canonical, private_node, private_fork, or noncanonical_client.
canonical with subject_to_terms exactly True returns standing conditional.
private_node, private_fork, and noncanonical_client with subject_to_terms
exactly False return standing uncontrolled.
subject_to_terms stays off the row.
It is not the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the scope.
The same scope does not write again.
A different subject_to_terms does not write that scope again.
A different scope is another row.
A scope of only spaces is not a row.
A case-different scope is not a row.
An empty scope is not a row.
A different accepted bit for that scope is history_rewrite and leaves the
row.
A different standing for that scope is history_rewrite and leaves the row.
A different readable bit for that scope is history_rewrite and leaves the
row.
A kind that is not operator standing returns without a write.
A missing kind still records the row.
A kind that is not a string and is not operator standing returns without a
write.
A kind that is a string subclass of operator standing is history_rewrite.
A returned scope that is missing, not a string, empty, a string subclass,
or not one of the four is history_rewrite.
A returned standing that is missing, not a string, empty, a string
subclass, or not the standing for that scope is history_rewrite.
A string subclass is not a string.
A string subclass of a scope does not pass the check.
It is scope_missing.
The check does not return a string subclass.
A returned scope that is a string subclass is history_rewrite.
A returned standing that is a string subclass is history_rewrite.
The store does not add a subclass rule.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names subject_to_terms, a balance, a SOL hold, an internal
economy, plugin object semantics, or a fee is history_rewrite when that
value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A scope that is not a string or is empty is scope_missing.
That refusal is checked before the subject bit.
A string subclass of a scope is scope_missing.
A string subclass of canonical is scope_missing.
A string subclass of private_node is scope_missing.
An empty scope is scope_missing even when the subject bit is not True or
False.
An empty scope is scope_missing even when the subject bit is False.
A subject bit that is not exactly True and not exactly False is
dishonest_claim.
That refusal is checked after the scope is a non-empty string and before
standing_mismatch.
A subject bit of None is dishonest_claim.
A subject bit of 1 is dishonest_claim.
A subject bit of 0 is dishonest_claim.
A subject bit that is a string is dishonest_claim.
A string subclass of a subject bit is dishonest_claim.
canonical with a subject bit of None is dishonest_claim, not
standing_mismatch.
A scope of only spaces with a subject bit of None is dishonest_claim, not
scope_unknown.
relay with a subject bit of None is dishonest_claim, not scope_unknown.
canonical with subject_to_terms False is standing_mismatch.
That refusal is checked before scope_unknown.
private_node, private_fork, and noncanonical_client with subject_to_terms
True are standing_mismatch.
A case-different private_node with subject_to_terms True is scope_unknown,
not standing_mismatch.
A scope that is not one of the four is scope_unknown.
A scope of only spaces is scope_unknown when the subject bit is True or
False.
A case-different scope is scope_unknown.
A trailing space on canonical is scope_unknown.
Any other scope is scope_unknown.
The check uses type identity on the scope.
It does not accept a string subclass.
The check uses identity on the subject bit.
It accepts only True or False.
It does not accept 1.
The store does not add a looser rule.
A missing scope, a dishonest claim, a standing mismatch, and an unknown
scope write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not suspend.
It does not delist.
It does not ban.
It does not store subject_to_terms.
It does not store a private key.
The claim is readable.
The scope is one section 1, 2, and 7 scope the check returned.
canonical standing is conditional.
A private node, a private fork, and a non-canonical client are
uncontrolled.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_operator_standing import (
    ObservationError,
    check_operator_standing,
)

_TABLE = "live_operator_standing"
_KIND = "operator_standing"
_STANDING = {
    "canonical": "conditional",
    "private_node": "uncontrolled",
    "private_fork": "uncontrolled",
    "noncanonical_client": "uncontrolled",
}
_CLOSED = (
    "subject_to_terms",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_operator_standing (
    kind TEXT NOT NULL,
    scope TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    standing TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, scope)
)
"""

_INSERT = """
INSERT INTO live_operator_standing (
    kind, scope, accepted, standing, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, scope, accepted, standing, readable
FROM live_operator_standing
WHERE kind = ? AND scope = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_operator_standing table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_operator_standing_no_update",
        """
        CREATE TRIGGER live_operator_standing_no_update
        BEFORE UPDATE ON live_operator_standing
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_operator_standing_no_delete",
        """
        CREATE TRIGGER live_operator_standing_no_delete
        BEFORE DELETE ON live_operator_standing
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


def _standing_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    scope = accepted.get("scope")
    if type(scope) is not str or scope not in _STANDING:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    standing = accepted.get("standing")
    if type(standing) is not str or standing != _STANDING[scope]:
        raise ObservationError("history_rewrite")
    return (
        kind,
        scope,
        1,
        _STANDING[scope],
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


def store_operator_standing(
    conn: sqlite3.Connection,
    *,
    scope: object,
    subject_to_terms: object,
) -> dict[str, object]:
    """Store one accepted scope. The same scope does not write again."""
    accepted = check_operator_standing(
        scope=scope,
        subject_to_terms=subject_to_terms,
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
    key = _standing_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
