"""Store one live skeleton acceptance after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A case is written only after check_skeleton_acceptance accepts it.
This module does not copy those rules.
The check returns the case and the accepted bit, so those stay on the row.
The check does not return a kind, a reason, a compact bit, a distinct bit,
a readable bit, or a stored bit.
The row records the kind, the case, the accepted bit, and that the row is
readable.
The kind is skeleton_acceptance.
The accepted bit is true.
Section 12 is the acceptance cases.
A case is one of the fourteen accepted cases.
A repeated inspect is not a full raw world dump.
A card carries only its own envelope.
Ambiguous overlap is impossible because topology rejects it earlier.
Portal access denial is distinct from an ordinary movement rejection.
The reason stays off the row.
The compact bit stays off the row.
The distinct bit stays off the row.
They are not the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the case.
The same case does not write again.
A compact bit the check accepts does not write it again.
A distinct bit the check does not read does not write it again.
A reason the check does not read does not write it again.
A different case is another row.
A case of only spaces is not a row.
A case-different case is not a row.
An empty case is not a row.
A different accepted bit for that case is history_rewrite and leaves the row.
A different readable bit for that case is history_rewrite and leaves the row.
A kind that is not skeleton acceptance returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton acceptance returns without
a write.
A kind that is a string subclass of skeleton acceptance is history_rewrite.
A returned case that is missing, not a string, empty, a string subclass, or
not one of the fourteen is history_rewrite.
A string subclass is not a string.
A string subclass of a case passes the check when the value matches and is
history_rewrite.
It is not a row.
The check can return a string subclass.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a reason, a compact bit, a distinct bit, a balance, a
SOL hold, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A case that is not a string, empty, or only spaces is case_missing.
That refusal is checked before the compact bit.
A string subclass of an empty case is case_missing.
A string subclass of a case of only spaces is case_missing.
A compact bit that is exactly false on an accepted case is raw_dump.
That refusal is checked after case_missing and only for an accepted case.
A string subclass of an accepted case with a compact bit that is exactly
false is raw_dump.
A reasoned refusal without a reason is reason_missing.
A reasoned refusal with a reason is that case code.
The reasoned refusals are out_of_bounds, blocked_geometry, invalid_seed,
growth_blocked, expand_into_room, contact_not_edge, portal_incomplete, and
portal_inactive.
A reason of only spaces is reason_missing.
A reason that is not a string is reason_missing.
A string subclass of a reason counts.
overlap_state is overlap_rejected.
It does not read the compact bit, the distinct bit, or the reason.
portal_access_denied with a distinct bit that is exactly false is
reason_not_distinct.
That refusal is checked before the reason.
portal_access_denied without a reason is reason_missing.
portal_access_denied with a reason is portal_access_denied.
Any other case is case_unknown.
A case of only spaces is case_missing, not case_unknown.
A case-different case is case_unknown.
A trailing space on an accepted case is case_unknown.
A case that is not a string is case_missing, not case_unknown.
A string subclass of a case that is not accepted, not a reasoned refusal,
not overlap_state, and not portal_access_denied is case_unknown.
The check uses identity with False on the compact bit and on the distinct
bit.
It does not require a bool.
A non-bool compact bit the check accepts is the same row and stays off it.
A distinct bit on an accepted case is not read.
A reason on an accepted case is not read.
The store does not add a bool rule.
A missing case, a raw dump, a missing reason, a reasoned refusal, an
overlap, a reason that is not distinct, a portal access denial, and an
unknown case write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a case passes.
It does not run the world.
It does not store a reason.
It does not store a compact bit.
It does not store a distinct bit.
It does not store a private key.
The claim is readable.
The case is one section 12 case the check returned.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_acceptance import (
    ObservationError,
    check_skeleton_acceptance,
)

_TABLE = "live_skeleton_acceptance"
_KIND = "skeleton_acceptance"
_CASES = frozenset(
    {
        "inspect_position",
        "valid_move",
        "compact_move_event",
        "resolve_inside_room",
        "boundary_updates_room",
        "valid_seed",
        "legal_grow",
        "inspect_portal",
        "portal_arrives",
        "room_card",
        "participants_card",
        "portals_card",
        "objects_card",
        "delta_read",
    }
)
_CLOSED = (
    "reason",
    "compact",
    "distinct",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_acceptance (
    kind TEXT NOT NULL,
    "case" TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, "case")
)
"""

_INSERT = """
INSERT INTO live_skeleton_acceptance (
    kind, "case", accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, "case", accepted, readable
FROM live_skeleton_acceptance
WHERE kind = ? AND "case" = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_acceptance table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_acceptance_no_update",
        """
        CREATE TRIGGER live_skeleton_acceptance_no_update
        BEFORE UPDATE ON live_skeleton_acceptance
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_acceptance_no_delete",
        """
        CREATE TRIGGER live_skeleton_acceptance_no_delete
        BEFORE DELETE ON live_skeleton_acceptance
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


def _acceptance_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    case = accepted.get("case")
    if type(case) is not str or case not in _CASES:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        case,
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


def store_skeleton_acceptance(
    conn: sqlite3.Connection,
    *,
    case: object,
    reason: object = None,
    compact: object = True,
    distinct: object = True,
) -> dict[str, object]:
    """Store one accepted case. The same case does not write again."""
    accepted = check_skeleton_acceptance(
        case=case,
        reason=reason,
        compact=compact,
        distinct=distinct,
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
    key = _acceptance_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
