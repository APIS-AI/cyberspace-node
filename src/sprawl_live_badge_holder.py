"""Store one live badge-holder action after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An action is written only after check_badge_holder accepts it.
This module does not copy those rules.
The check returns the accepted bit and the action, so those stay on the row.
The check does not return a kind, holds_badge, a readable bit, or a stored bit.
The row records the kind, the action, the accepted bit, and that the row is
readable.
The kind is badge_holder.
The accepted bit is true.
Section 3.2 is the identity restriction on canonical badges.
An identity may only choose whether to display a badge it actually holds.
This store does not award a badge.
display with holds_badge exactly True returns action display.
hide with holds_badge exactly True or exactly False returns action hide.
holds_badge stays off the row.
It is not the row.
The forbidden actions stay off the row.
They are self_award, redefine_semantics, and edit_provenance.
They are not the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the action.
display and hide are two rows.
The same action does not write again.
A different holds_badge does not write hide again.
An action of only spaces is not a row.
A case-different action is not a row.
An empty action is not a row.
A different accepted bit for that action is history_rewrite and leaves the
row.
A different readable bit for that action is history_rewrite and leaves the
row.
A kind that is not badge holder returns without a write.
A missing kind still records the row.
A kind that is not a string and is not badge holder returns without a write.
A kind that is a string subclass of badge holder is history_rewrite.
A returned action that is missing, not a string, empty, a string subclass,
or not display or hide is history_rewrite.
A string subclass is not a string.
The check uses isinstance on the action.
A non-empty string subclass is not action_missing.
An empty action, including a string subclass of an empty action, is
action_missing.
That refusal is checked before the held bit.
The store does not add a stricter input rule.
The check returns a plain string.
The check does not return a string subclass.
A returned action that is a string subclass is history_rewrite.
The store does not add a subclass rule on the result.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names holds_badge, self_award, redefine_semantics,
edit_provenance, a balance, a SOL hold, an internal economy, plugin object
semantics, or a fee is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
An action that is not a string or is empty is action_missing.
A string subclass of an empty action is action_missing.
An empty action is action_missing even when the held bit is not True or
False.
An empty action is action_missing even when the held bit is False.
A held bit that is not exactly True and not exactly False is dishonest_claim.
That refusal is checked after the action is a non-empty string and before
holder_forbidden.
A held bit of None is dishonest_claim.
A held bit of 1 is dishonest_claim.
A held bit of 0 is dishonest_claim.
A held bit that is a string is dishonest_claim.
A string subclass of a held bit is dishonest_claim.
display with a held bit of None is dishonest_claim, not not_held.
A forbidden action with a held bit of None is dishonest_claim, not
holder_forbidden.
An action of only spaces with a held bit of None is dishonest_claim, not
action_unknown.
A forbidden action is holder_forbidden when the held bit is an exact bool.
self_award, redefine_semantics, and edit_provenance are holder_forbidden.
A string subclass of a forbidden action is holder_forbidden, not
action_missing, when the held bit is an exact bool.
A case-different forbidden action is action_unknown, not holder_forbidden.
display with holds_badge False is not_held.
A string subclass of display with holds_badge False is not_held.
A string subclass of display with holds_badge True returns action display.
A string subclass of hide returns action hide.
hide is accepted for either exact held bit.
An action of only spaces is action_unknown when the held bit is an exact
bool.
A case-different display is action_unknown.
A case-different hide is action_unknown.
A trailing space on display is action_unknown.
Any other action is action_unknown.
The check uses isinstance on the action.
It accepts a non-empty string subclass.
The check uses identity on the held bit.
It accepts only True or False.
It does not accept 1.
The store does not add a looser rule.
The store does not add a stricter input rule.
A missing action, a dishonest claim, a forbidden action, a display without
the badge, and an unknown action write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not award a badge.
It does not store holds_badge.
It does not store a forbidden action.
It does not store a private key.
The claim is readable.
The action is display or hide.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_badge_holder import (
    ObservationError,
    check_badge_holder,
)

_TABLE = "live_badge_holder"
_KIND = "badge_holder"
_ACTIONS = frozenset({"display", "hide"})
_CLOSED = (
    "holds_badge",
    "self_award",
    "redefine_semantics",
    "edit_provenance",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_badge_holder (
    kind TEXT NOT NULL,
    action TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, action)
)
"""

_INSERT = """
INSERT INTO live_badge_holder (
    kind, action, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, action, accepted, readable
FROM live_badge_holder
WHERE kind = ? AND action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_badge_holder table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_badge_holder_no_update",
        """
        CREATE TRIGGER live_badge_holder_no_update
        BEFORE UPDATE ON live_badge_holder
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_badge_holder_no_delete",
        """
        CREATE TRIGGER live_badge_holder_no_delete
        BEFORE DELETE ON live_badge_holder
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
    if type(action) is not str or action not in _ACTIONS:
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


def store_badge_holder(
    conn: sqlite3.Connection,
    *,
    action: object,
    holds_badge: object,
) -> dict[str, object]:
    """Store one accepted action. The same action does not write again."""
    accepted = check_badge_holder(
        action=action,
        holds_badge=holds_badge,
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
    key = _action_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
