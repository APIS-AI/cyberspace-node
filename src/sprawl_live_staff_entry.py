"""Store one live staff-entry claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_staff_entry accepts it.
This module does not copy those rules.
The check returns the accepted bit, the action, and the listing, so those
stay on the row.
The check does not return a kind, credential_only, live_grant,
foreign_network, a readable bit, or a stored bit.
The row records the kind, the action, the listing, the accepted bit, and
that the row is readable.
The kind is staff_entry.
The accepted bit is true.
The listing on every accepted row is kept.
Section 5 is APIS staff access.
A staff credential is not entry.
Without a live grant, staff are any other identity, and kick, ban, or
refuse does not delist.
With a live grant, admit keeps the listing.
This store does not record a listing withdrawal.
The node cannot restore one.
A foreign network is not bound.
The open node does not implement the grant.
credential_only, live_grant, and foreign_network stay off the row.
They are not the row.
An action is admit, kick, ban, or refuse.
admit is accepted only when live_grant is exactly True, credential_only is
exactly False, and foreign_network is exactly False.
kick, ban, and refuse are accepted when live_grant is exactly False and
foreign_network is exactly False.
credential_only may be exactly True or exactly False on those three.
That bit does not make another row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the action.
Those four actions are four rows.
The same action does not write again.
A different credential_only does not write refuse again.
A different accepted bit for that action is history_rewrite and leaves the
row.
A different readable bit for that action is history_rewrite and leaves the
row.
A different listing for that action is history_rewrite and leaves the row.
A kind that is not staff entry returns without a write.
A missing kind still records the row.
A kind that is not a string and is not staff entry returns without a write.
A kind that is a string subclass of staff entry is history_rewrite.
A returned action that is missing, not a string, empty, a string subclass,
or not one of the four is history_rewrite.
A returned listing that is missing, not a string, empty, a string subclass,
or not kept is history_rewrite.
A string subclass is not a string.
The check uses type identity on the action.
An action that is not a string or is empty is action_missing.
That refusal is checked before the flags.
A string subclass of admit is action_missing.
A string subclass of an empty action is action_missing.
An empty action is action_missing even when a flag is not an exact bool.
The store does not add a stricter input rule.
The check returns a plain string action and the plain string kept.
The check does not return a string subclass.
A returned action that is a string subclass is history_rewrite.
A returned listing that is a string subclass is history_rewrite.
The store does not add a subclass rule on the result.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names credential_only, live_grant, foreign_network, a
balance, a SOL hold, an internal economy, plugin object semantics, or a fee
is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A flag that is not exactly True and not exactly False is dishonest_claim.
credential_only is first.
live_grant is second.
foreign_network is third.
That refusal is checked after the action is a non-empty plain string and
before action_unknown.
A flag of 1 or 0 is dishonest_claim.
A string flag is dishonest_claim.
An unknown action with a flag that is not an exact bool is dishonest_claim,
not action_unknown.
An action that is not admit, kick, ban, or refuse is action_unknown when
the three flags are exact bools.
A case-different admit is action_unknown.
An action of only spaces is action_unknown.
foreign_network True is foreign_not_bound.
That refusal is checked after action_unknown and before claim_mismatch.
A known action on a foreign network is foreign_not_bound even when
credential_only and live_grant are both True.
An unknown action on a foreign network is action_unknown, not
foreign_not_bound.
credential_only True and live_grant True is claim_mismatch when
foreign_network is False.
That refusal is checked before credential_not_entry and before
staff_removal.
admit with both True is claim_mismatch, not credential_not_entry.
kick with both True is claim_mismatch, not staff_removal.
admit with live_grant False is credential_not_entry, including when
credential_only is False.
kick, ban, or refuse with live_grant True and credential_only False is
staff_removal.
The check uses type identity on the action.
It does not accept a string subclass.
The check uses identity on the three flags.
It accepts only True or False.
It does not accept 1.
The store does not add a looser rule.
The store does not add a stricter input rule.
A missing action, a dishonest claim, an unknown action, a foreign network,
a mismatched claim, an admit without a live grant, and a removal write
nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not record a listing withdrawal.
The node cannot restore one.
It does not delist a node.
It does not store credential_only.
It does not store live_grant.
It does not store foreign_network.
It does not store a private key.
The claim is readable.
The action is admit, kick, ban, or refuse.
The listing is kept.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_staff_entry import (
    ObservationError,
    check_staff_entry,
)

_TABLE = "live_staff_entry"
_KIND = "staff_entry"
_LISTING = "kept"
_ACTIONS = frozenset({"admit", "kick", "ban", "refuse"})
_CLOSED = (
    "credential_only",
    "live_grant",
    "foreign_network",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_staff_entry (
    kind TEXT NOT NULL,
    action TEXT NOT NULL,
    listing TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, action)
)
"""

_INSERT = """
INSERT INTO live_staff_entry (
    kind, action, listing, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, action, listing, accepted, readable
FROM live_staff_entry
WHERE kind = ? AND action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_staff_entry table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_staff_entry_no_update",
        """
        CREATE TRIGGER live_staff_entry_no_update
        BEFORE UPDATE ON live_staff_entry
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_staff_entry_no_delete",
        """
        CREATE TRIGGER live_staff_entry_no_delete
        BEFORE DELETE ON live_staff_entry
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
    listing = accepted.get("listing")
    if type(listing) is not str or listing != _LISTING:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        action,
        listing,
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


def store_staff_entry(
    conn: sqlite3.Connection,
    *,
    credential_only: object,
    live_grant: object,
    action: object,
    foreign_network: object,
) -> dict[str, object]:
    """Store one accepted action. The same action does not write again."""
    accepted = check_staff_entry(
        credential_only=credential_only,
        live_grant=live_grant,
        action=action,
        foreign_network=foreign_network,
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
