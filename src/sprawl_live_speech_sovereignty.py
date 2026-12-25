"""Store one live speech sovereignty after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A local policy is written only after check_speech_sovereignty accepts it.
This module does not copy those rules.
The check returns the local policy and the accepted bit, so those stay on the row.
The check does not return a kind, a safe-space claim, a foreign-network bit, a
readable bit, or a stored bit.
The row records the kind, the local policy, the accepted bit, and that the row
is readable.
The kind is speech_sovereignty.
The accepted bit is true.
Section 5 is local speech sovereignty.
A sovereign operator may run a stricter local policy.
The canonical grid does not promise every node is a universal safe space.
Staff entry is an identity-server rule and does not bind a foreign network.
This store does not grant staff entry.
A local policy is stricter, own_client, own_plugins, or paid_relay.
claims_universal_safe_space and foreign_network stay off the row.
They are not the row.
The accepted pair is both exactly False.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the local policy.
The same local policy does not write again.
A safe-space claim of False and a foreign network of False do not write it
again.
A different local policy is another row.
A local policy of only spaces is not a row.
A case-different local policy is not a row.
An empty local policy is not a row.
A different accepted bit for that local policy is history_rewrite and leaves
the row.
A different readable bit for that local policy is history_rewrite and leaves
the row.
A kind that is not speech sovereignty returns without a write.
A missing kind still records the row.
A kind that is not a string and is not speech sovereignty returns without a
write.
A kind that is a string subclass of speech sovereignty is history_rewrite.
A returned local policy that is missing, not a string, empty, a string
subclass, or not one of the four is history_rewrite.
A string subclass is not a string.
A string subclass of a local policy does not pass the check.
It is local_policy_missing.
The check does not return a string subclass.
A returned local policy that is a string subclass is history_rewrite.
The store does not add a subclass rule.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a safe-space claim, a foreign network, a balance, a SOL
hold, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A local policy that is not a string or is empty is local_policy_missing.
That refusal is checked before the safe-space claim and the foreign network.
A string subclass of a local policy is local_policy_missing.
A string subclass of stricter is local_policy_missing.
A string subclass of canonical_values_required is local_policy_missing.
An empty local policy is local_policy_missing even when a flag is not True or
False.
An empty local policy is local_policy_missing even when the foreign network is
True.
An empty local policy is local_policy_missing even when the safe-space claim
is True.
A safe-space claim or a foreign network that is not exactly True and not
exactly False is dishonest_claim.
That refusal is checked after the local policy is a non-empty string and
before the foreign network.
A safe-space claim of None is dishonest_claim.
A safe-space claim of 1 is dishonest_claim.
A safe-space claim of 0 is dishonest_claim.
A safe-space claim that is a string is dishonest_claim.
A string subclass of a safe-space claim is dishonest_claim.
A foreign network of None is dishonest_claim.
A foreign network of 1 is dishonest_claim.
A foreign network of 0 is dishonest_claim.
A foreign network that is a string is dishonest_claim.
A string subclass of a foreign network is dishonest_claim.
stricter with a safe-space claim of None is dishonest_claim, not
safe_space_refused.
stricter with a foreign network of None is dishonest_claim, not
foreign_not_bound.
canonical_values_required with a safe-space claim of None is dishonest_claim,
not sovereignty_refused.
A local policy of only spaces with a safe-space claim of None is
dishonest_claim, not local_policy_unknown.
A foreign network of True is foreign_not_bound.
That refusal is checked before the safe-space claim.
A foreign network of True with a safe-space claim of True is foreign_not_bound.
A foreign network of True with canonical_values_required is foreign_not_bound.
A foreign network of True with a local policy of only spaces is
foreign_not_bound.
A case-different stricter with a foreign network of True is foreign_not_bound,
not local_policy_unknown.
A safe-space claim of True is safe_space_refused when the foreign network is
False.
That refusal is checked before sovereignty_refused.
canonical_values_required with a safe-space claim of True is
safe_space_refused, not sovereignty_refused.
A local policy of only spaces with a safe-space claim of True is
safe_space_refused.
A case-different stricter with a safe-space claim of True is
safe_space_refused.
canonical_values_required is sovereignty_refused when both flags are exactly
False.
A case-different canonical_values_required is local_policy_unknown.
A trailing space on canonical_values_required is local_policy_unknown.
A local policy of only spaces is local_policy_unknown when both flags are
exactly False.
A case-different local policy is local_policy_unknown.
A trailing space on stricter is local_policy_unknown.
Any other local policy is local_policy_unknown.
The check uses type identity on the local policy.
It does not accept a string subclass.
The check uses identity on the safe-space claim and the foreign network.
It accepts only True or False.
It does not accept 1.
The store does not add a looser rule.
A missing local policy, a dishonest claim, a bound foreign network, a claimed
universal safe space, a required canonical value, and an unknown local policy
write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when the
result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not grant staff entry.
It does not bind a foreign network.
It does not promise a universal safe space.
It does not require canonical values.
It does not store the safe-space claim.
It does not store the foreign network.
It does not store a private key.
The claim is readable.
The local policy is one section 5 local policy the check returned.
A foreign network is not bound.
A claimed universal safe space is refused.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_speech_sovereignty import (
    ObservationError,
    check_speech_sovereignty,
)

_TABLE = "live_speech_sovereignty"
_KIND = "speech_sovereignty"
_POLICIES = frozenset(
    {
        "stricter",
        "own_client",
        "own_plugins",
        "paid_relay",
    }
)
_CLOSED = (
    "claims_universal_safe_space",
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
CREATE TABLE IF NOT EXISTS live_speech_sovereignty (
    kind TEXT NOT NULL,
    local_policy TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, local_policy)
)
"""

_INSERT = """
INSERT INTO live_speech_sovereignty (
    kind, local_policy, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, local_policy, accepted, readable
FROM live_speech_sovereignty
WHERE kind = ? AND local_policy = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_speech_sovereignty table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_speech_sovereignty_no_update",
        """
        CREATE TRIGGER live_speech_sovereignty_no_update
        BEFORE UPDATE ON live_speech_sovereignty
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_speech_sovereignty_no_delete",
        """
        CREATE TRIGGER live_speech_sovereignty_no_delete
        BEFORE DELETE ON live_speech_sovereignty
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


def _sovereignty_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    local_policy = accepted.get("local_policy")
    if type(local_policy) is not str or local_policy not in _POLICIES:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        local_policy,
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


def store_speech_sovereignty(
    conn: sqlite3.Connection,
    *,
    local_policy: object,
    claims_universal_safe_space: object,
    foreign_network: object,
) -> dict[str, object]:
    """Store one accepted local policy. The same policy does not write again."""
    accepted = check_speech_sovereignty(
        local_policy=local_policy,
        claims_universal_safe_space=claims_universal_safe_space,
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
    key = _sovereignty_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
