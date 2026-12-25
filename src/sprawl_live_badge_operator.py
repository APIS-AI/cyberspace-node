"""Store one live badge-operator action after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An action is written only after check_badge_operator accepts it.
This module does not copy those rules.
The check returns the accepted bit and the action, so those stay on the row.
The check does not return a kind, a readable bit, or a stored bit.
The row records the kind, the action, the accepted bit, and that the row is
readable.
The kind is badge_operator.
The accepted bit is true.
Section 3.1 is the operator restriction on canonical badges.
Canonical badges mean the same thing on every compliant node.
An operator must not mint, redefine, or falsely present one.
The only accepted action is display_granted.
The five forbidden actions stay off the row.
They are mint_fake, alter_meaning, display_ungranted, suppress_provenance,
and present_local_as_canonical.
They are not the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the action.
The same action does not write again.
The check returns one action, display_granted.
A different action is not a row.
An action of only spaces is not a row.
A case-different action is not a row.
An empty action is not a row.
A different accepted bit for that action is history_rewrite and leaves the
row.
A different readable bit for that action is history_rewrite and leaves the
row.
A kind that is not badge operator returns without a write.
A missing kind still records the row.
A kind that is not a string and is not badge operator returns without a
write.
A kind that is a string subclass of badge operator is history_rewrite.
A returned action that is missing, not a string, empty, a string subclass,
or not display_granted is history_rewrite.
A string subclass is not a string.
A string subclass of an action does not pass the check.
It is action_missing.
That refusal is checked before operator_forbidden.
The check does not return a string subclass.
A returned action that is a string subclass is history_rewrite.
The store does not add a subclass rule.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names mint_fake, alter_meaning, display_ungranted,
suppress_provenance, present_local_as_canonical, a balance, a SOL hold, an
internal economy, plugin object semantics, or a fee is history_rewrite when
that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
An action that is not a string or is empty is action_missing.
A string subclass of an action is action_missing.
A string subclass of display_granted is action_missing.
A string subclass of mint_fake is action_missing, not operator_forbidden.
An empty action is action_missing.
display_granted is the only accepted action.
mint_fake, alter_meaning, display_ungranted, suppress_provenance, and
present_local_as_canonical are operator_forbidden.
A case-different forbidden action is action_unknown, not operator_forbidden.
An action of only spaces is action_unknown.
A case-different display_granted is action_unknown.
A trailing space on display_granted is action_unknown.
Any other action is action_unknown.
The check uses type identity on the action.
It does not accept a string subclass.
The store does not add a looser rule.
A missing action, a forbidden action, and an unknown action write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not mint a badge.
It does not store a forbidden action.
It does not store a private key.
The claim is readable.
The action is display_granted.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_badge_operator import (
    ObservationError,
    check_badge_operator,
)

_TABLE = "live_badge_operator"
_KIND = "badge_operator"
_ACTION = "display_granted"
_CLOSED = (
    "mint_fake",
    "alter_meaning",
    "display_ungranted",
    "suppress_provenance",
    "present_local_as_canonical",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_badge_operator (
    kind TEXT NOT NULL,
    action TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, action)
)
"""

_INSERT = """
INSERT INTO live_badge_operator (
    kind, action, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, action, accepted, readable
FROM live_badge_operator
WHERE kind = ? AND action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_badge_operator table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_badge_operator_no_update",
        """
        CREATE TRIGGER live_badge_operator_no_update
        BEFORE UPDATE ON live_badge_operator
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_badge_operator_no_delete",
        """
        CREATE TRIGGER live_badge_operator_no_delete
        BEFORE DELETE ON live_badge_operator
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


def _action_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    action = accepted.get("action")
    if type(action) is not str or action != _ACTION:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        action,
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


def store_badge_operator(
    conn: sqlite3.Connection,
    *,
    action: object,
) -> dict[str, object]:
    """Store one accepted action. The same action does not write again."""
    accepted = check_badge_operator(action=action)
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
    key = _action_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
