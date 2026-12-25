"""Store one live presentation-spoof claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_presentation_spoof accepts it.
This module does not copy those rules.
The check returns only the accepted bit, so that stays on the row.
The check does not return a kind, a readable bit, or a stored bit.
The row records the kind, the accepted bit, and that the row is readable.
The kind is presentation_spoof.
The accepted bit is true.
Section 4 is canonical presentation spoofing.
An operator must not show a canonical badge that was never granted, an
APIS-official badge on a non-official identity, or a local decoration as a
canonical honor, office, or trust marker.
shows_ungranted, shows_apis_on_nonofficial, and local_as_canonical_honor
stay off the row.
They are not the row.
All three exactly False is the only accepted claim.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is that one claim.
The same claim does not write again.
A True flag does not write another row.
A different accepted bit for that claim is history_rewrite and leaves the
row.
A different readable bit for that claim is history_rewrite and leaves the
row.
The check uses identity on each flag, in signature order.
A flag that is not exactly True and not exactly False is dishonest_claim.
That is checked before any True refusal.
shows_ungranted is first.
shows_apis_on_nonofficial is second.
local_as_canonical_honor is third.
A flag of 1 or 0 is dishonest_claim.
A string is dishonest_claim.
A string subclass of a flag is dishonest_claim.
shows_ungranted True is ungranted_badge when the other two flags are exact
bools, even when another flag is also True.
shows_ungranted True with a later flag that is not an exact bool is
dishonest_claim, not ungranted_badge.
shows_apis_on_nonofficial True is unofficial_apis when shows_ungranted is
False and local_as_canonical_honor is an exact bool.
local_as_canonical_honor True is honor_spoof when the first two flags are
False.
The check returns no string.
A returned accepted bit that is missing, not a bool, or not true is
history_rewrite.
A kind that is not presentation spoof returns without a write.
A missing kind still records the row.
A kind that is not a string and is not presentation spoof returns without a
write.
A kind that is a string subclass of presentation spoof is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names shows_ungranted, shows_apis_on_nonofficial,
local_as_canonical_honor, a balance, a SOL hold, an internal economy, plugin
object semantics, or a fee is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
The store does not add a looser rule.
The store does not add a stricter input rule.
A dishonest claim, an ungranted badge, an unofficial APIS mark, and a local
decoration shown as a canonical honor write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not show an ungranted badge.
It does not show an unofficial APIS mark.
It does not show a local decoration as a canonical honor.
It does not store the three flags.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_presentation_spoof import (
    ObservationError,
    check_presentation_spoof,
)

_TABLE = "live_presentation_spoof"
_KIND = "presentation_spoof"
_CLOSED = (
    "shows_ungranted",
    "shows_apis_on_nonofficial",
    "local_as_canonical_honor",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_presentation_spoof (
    kind TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind)
)
"""

_INSERT = """
INSERT INTO live_presentation_spoof (
    kind, accepted, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, accepted, readable
FROM live_presentation_spoof
WHERE kind = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_presentation_spoof table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_presentation_spoof_no_update",
        """
        CREATE TRIGGER live_presentation_spoof_no_update
        BEFORE UPDATE ON live_presentation_spoof
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_presentation_spoof_no_delete",
        """
        CREATE TRIGGER live_presentation_spoof_no_delete
        BEFORE DELETE ON live_presentation_spoof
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


def _claim_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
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
        (key[0],),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_presentation_spoof(
    conn: sqlite3.Connection,
    *,
    shows_ungranted: object,
    shows_apis_on_nonofficial: object,
    local_as_canonical_honor: object,
) -> dict[str, object]:
    """Store the one accepted claim. The same claim does not write again."""
    accepted = check_presentation_spoof(
        shows_ungranted=shows_ungranted,
        shows_apis_on_nonofficial=shows_apis_on_nonofficial,
        local_as_canonical_honor=local_as_canonical_honor,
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
    key = _claim_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
