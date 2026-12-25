"""Store one live runtime avatar claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_avatar accepts it.
This module does not copy those rules.
The check returns the accepted bit and the claim.
It does not return stored.
A missing stored bit still records the row.
The row does not have a stored column.
The check does not return a kind or a readable bit.
Those stay off the returned dict.
The row records the kind, the claim, the accepted bit, and that the row
is readable.
The kind is runtime_avatar.
The accepted bit is true.
Section 3 Avatars is the runtime avatar claim.
An avatar is node-local presentation and control state, not a canonical
registry identity.
Humans and agents are not avatars by default.
The acting identity stays accountable and visible.
Control does not transfer ownership.
Inventory ownership stays separate.
A grant is revocable local control, not identity reassignment.
Accepted claims are local_presentation, accountable_identity,
control_without_ownership, inventory_separate, and grant_revocable.
Those five claims are five rows.
canonical_identity is not_identity.
default_avatar is not_default.
hide_actor is actor_hidden.
control_is_ownership is ownership_unchanged.
grant_reassigns_identity is not_reassignment.
Those are not rows.
An unknown claim is claim_unknown.
An empty claim or a claim that is not a string is claim_missing.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the claim.
The same claim does not write again.
A different accepted bit for that claim is history_rewrite and leaves
the row.
A different readable bit for that claim is history_rewrite and leaves
the row.
The check uses isinstance on the claim.
A string subclass is a string for the check.
An empty claim, including a string subclass of an empty claim, is
claim_missing.
That refusal is checked before the refusal map.
A string subclass of a refusal key is that refusal.
A string subclass of an accepted claim passes the check, and the
returned claim is that subclass.
A returned claim that is a string subclass is history_rewrite.
It is not a row.
The store does not add a stricter input rule.
A string subclass of an unknown claim is claim_unknown.
The order is claim_missing, then not_identity, then not_default, then
actor_hidden, then ownership_unchanged, then not_reassignment, then the
five accepts, then claim_unknown.
The check returns the claim it was given.
A returned claim that is missing, not a string, empty, a string
subclass, or not one of the five claims is history_rewrite.
A kind that is not runtime avatar returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime avatar returns without
a write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime avatar is history_rewrite.
A plain kind of runtime avatar on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A missing claim, an unknown claim, a canonical identity, a default
avatar, a hidden actor, control treated as ownership, and a grant that
reassigns identity write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not create an avatar.
It does not store a private key.
The claim is readable.
The claim is one section 3 avatar claim.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_avatar import (
    ObservationError,
    check_runtime_avatar,
)

_TABLE = "live_runtime_avatar"
_KIND = "runtime_avatar"
_CLAIMS = frozenset({
    "local_presentation",
    "accountable_identity",
    "control_without_ownership",
    "inventory_separate",
    "grant_revocable",
})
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
CREATE TABLE IF NOT EXISTS live_runtime_avatar (
    kind TEXT NOT NULL,
    claim TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, claim)
)
"""

_INSERT = """
INSERT INTO live_runtime_avatar (
    kind, claim, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, claim, accepted, readable
FROM live_runtime_avatar
WHERE kind = ? AND claim = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_avatar table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_avatar_no_update",
        """
        CREATE TRIGGER live_runtime_avatar_no_update
        BEFORE UPDATE ON live_runtime_avatar
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_avatar_no_delete",
        """
        CREATE TRIGGER live_runtime_avatar_no_delete
        BEFORE DELETE ON live_runtime_avatar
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


def _avatar_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    claim = accepted.get("claim")
    if type(claim) is not str or claim not in _CLAIMS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        claim,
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


def store_runtime_avatar(
    conn: sqlite3.Connection,
    *,
    claim: object,
) -> dict[str, object]:
    """Store one accepted avatar claim. The same claim does not write again."""
    accepted = check_runtime_avatar(claim=claim)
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
    key = _avatar_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
