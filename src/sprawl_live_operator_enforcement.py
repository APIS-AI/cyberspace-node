"""Store one live operator-enforcement claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_operator_enforcement accepts it.
This module does not copy those rules.
The check returns the accepted bit, the outcome, and may_stop_federation,
so those stay on the row.
The check does not return a kind, trust_manipulation, future_term, a
readable bit, or a stored bit.
trust_manipulation is the argument name.
The returned key is may_stop_federation.
The row records the kind, the outcome, the federation bit, the accepted
bit, and that the row is readable.
The kind is operator_enforcement.
The accepted bit is true.
Sections 6, 8, and 9 are operator enforcement.
An outcome is warning, delist, node_ban, identity_sanction, or
group_sanction.
future_term exactly none is the only accepted future.
may_stop_federation is exactly the trust bit.
Both True and False are accepted for each outcome.
trust_manipulation and future_term stay off the row.
They are not the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the outcome and the federation bit.
Those ten pairs are ten rows.
The same pair does not write again.
A different federation bit for the same outcome is another row.
A different accepted bit for that pair is history_rewrite and leaves the
row.
A different readable bit for that pair is history_rewrite and leaves the
row.
A kind that is not operator enforcement returns without a write.
A missing kind still records the row.
A kind that is not a string and is not operator enforcement returns
without a write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of operator enforcement is history_rewrite.
A returned outcome that is missing, not a string, empty, a string
subclass, or not one of the five is history_rewrite.
A returned federation bit that is missing or not an exact bool is
history_rewrite.
Both True and False record.
The row stores that bit as 1 or 0.
A string subclass is not a string.
The check uses type identity on the outcome and on the future term.
An outcome that is not a string or is empty is outcome_missing.
That refusal is checked before the future term.
A string subclass of warning is outcome_missing.
A string subclass of an empty outcome is outcome_missing.
An empty outcome is outcome_missing even when the future term is empty
and even when the trust bit is not an exact bool.
The store does not add a stricter input rule.
The check returns the outcome it was given and the trust bit as
may_stop_federation.
The check does not return a string subclass.
A returned outcome that is a string subclass is history_rewrite.
The store does not add a subclass rule on the result.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names trust_manipulation, future_term, a balance, a SOL
hold, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A future term that is not a string or is empty is future_missing.
That refusal is checked after the outcome is a non-empty plain string and
before dishonest_claim.
A string subclass of none is future_missing.
A string subclass of relay_operation is future_missing, not not_current.
An empty future term is future_missing even when the trust bit is not an
exact bool.
A trust bit that is not exactly True and not exactly False is
dishonest_claim.
That refusal is checked after both strings are non-empty plain strings and
before not_current.
A trust bit of 1 or 0 is dishonest_claim.
A string trust bit is dishonest_claim.
A string subclass of a trust bit is dishonest_claim.
A later term with a trust bit that is not an exact bool is dishonest_claim,
not not_current.
An unknown outcome with a trust bit that is not an exact bool is
dishonest_claim, not outcome_unknown.
A future term of relay_operation, moderation_abuse, retention,
impersonation, or surname_misuse is not_current when the trust bit is an
exact bool.
That refusal is checked before future_unknown.
A case-different later term is future_unknown, not not_current.
A future term that is not none and is not one of those five is
future_unknown.
That refusal is checked before outcome_unknown.
future_term None with a capital N is future_unknown.
An outcome that is not one of the five is outcome_unknown when the future
term is none and the trust bit is an exact bool.
A case-different warning is outcome_unknown.
An outcome of only spaces is outcome_unknown.
The check uses type identity on the outcome and on the future term.
It does not accept a string subclass.
The check uses identity on the trust bit.
It accepts only True or False.
It does not accept 1.
The store does not add a looser rule.
The store does not add a stricter input rule.
A missing outcome, a missing future, a dishonest claim, a later term, an
unknown future, and an unknown outcome write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not warn, delist, or ban.
It does not apply the speech policy in section 9.
Section 8 items are not current rules.
It does not store trust_manipulation.
It does not store future_term.
It does not store a private key.
The claim is readable.
The outcome is warning, delist, node_ban, identity_sanction, or
group_sanction.
The federation bit is the trust bit.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_operator_enforcement import (
    ObservationError,
    check_operator_enforcement,
)

_TABLE = "live_operator_enforcement"
_KIND = "operator_enforcement"
_OUTCOMES = frozenset(
    {
        "warning",
        "delist",
        "node_ban",
        "identity_sanction",
        "group_sanction",
    }
)
_CLOSED = (
    "trust_manipulation",
    "future_term",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_operator_enforcement (
    kind TEXT NOT NULL,
    outcome TEXT NOT NULL,
    may_stop_federation INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, outcome, may_stop_federation)
)
"""

_INSERT = """
INSERT INTO live_operator_enforcement (
    kind, outcome, may_stop_federation, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, outcome, may_stop_federation, accepted, readable
FROM live_operator_enforcement
WHERE kind = ? AND outcome = ? AND may_stop_federation = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_operator_enforcement table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_operator_enforcement_no_update",
        """
        CREATE TRIGGER live_operator_enforcement_no_update
        BEFORE UPDATE ON live_operator_enforcement
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_operator_enforcement_no_delete",
        """
        CREATE TRIGGER live_operator_enforcement_no_delete
        BEFORE DELETE ON live_operator_enforcement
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


def _pair_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    outcome = accepted.get("outcome")
    if type(outcome) is not str or outcome not in _OUTCOMES:
        raise ObservationError("history_rewrite")
    federation = accepted.get("may_stop_federation")
    if federation is not True and federation is not False:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        outcome,
        1 if federation is True else 0,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_operator_enforcement(
    conn: sqlite3.Connection,
    *,
    outcome: object,
    trust_manipulation: object,
    future_term: object,
) -> dict[str, object]:
    """Store one accepted pair. The same pair does not write again."""
    accepted = check_operator_enforcement(
        outcome=outcome,
        trust_manipulation=trust_manipulation,
        future_term=future_term,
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
    key = _pair_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
