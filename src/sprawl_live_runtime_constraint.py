"""Store one live runtime constraint claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_constraint accepts it.
This module does not copy those rules.
The check returns the accepted bit and the claim.
It does not return stored.
A missing stored bit still records the row.
The row does not have a stored column.
The check does not return a kind or a readable bit.
Those stay off the returned dict.
The row records the kind, the claim, the accepted bit, and that the row
is readable.
The kind on the row is runtime_constraint.
The claim column is claim.
The accepted bit is true.
Section 5 defers websocket streaming, heartbeat disconnect detection,
ping/pong, cross-node stream relays, full direct-message end-to-end
crypto, room-level ACLs, and interpreted physics.
Section 6 keeps the runtime standalone, SQLite-backed in v1,
headless-capable, and independent from KLAW.
App-specific logic is pushed to a client, plugin, or forge.
Presence publication gates initial room-state delivery.
Witness convergence does not block that delivery.
A presence hash mismatch past the grace window stops consumption.
Accepted claims are standalone, sqlite, headless, independent_of_klaw,
presence_gates_delivery, witness_does_not_block, and mismatch_stops.
Those seven claims are seven rows.
Uniqueness is the claim.
The same claim does not write again.
Deferred claims are websocket, heartbeat_disconnect, ping_pong,
cross_node_relay, full_dm_e2e, room_acl, and interpreted_physics.
Those are not rows.
witness_blocks_delivery is witness_not_gate.
mismatch_ignored is mismatch_consumed.
app_logic is push_to_plugin.
klaw_required is not_independent.
Those are not rows.
An empty claim or a claim that is not a string is claim_missing.
That is checked first.
The check uses isinstance on the claim.
A string subclass is a string for the check.
A string subclass of an empty claim is claim_missing.
A string subclass of an accepted claim passes the check, and the
returned claim is that subclass.
A returned claim that is a string subclass is history_rewrite.
It is not a row.
The store does not add a stricter input rule.
A string subclass of a deferred name is deferred.
A string subclass of a refusal key raises that refusal.
A string subclass of another word is claim_unknown.
The order is claim_missing, then the refusal for that key, then
deferred, then the accepted claim, then claim_unknown.
A refusal is not deferred and not claim_unknown.
A deferred name is deferred, not claim_unknown.
A case-different claim, a claim of only spaces, and a trailing space
are claim_unknown.
The check returns the claim it was given and accepted true.
A returned claim that is missing, not a string, empty, a string
subclass, or not one of the seven is history_rewrite.
Changing the result claim to another word, including
runtime_constraint, is history_rewrite.
It does not return without a write.
A plain claim of standalone, sqlite, headless, independent_of_klaw,
presence_gates_delivery, witness_does_not_block, or mismatch_stops is
that row.
A kind that is not runtime constraint returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime constraint returns
without a write.
A kind that is a string subclass of another word returns without a
write.
A kind that is a string subclass of runtime constraint is
history_rewrite.
A plain kind of runtime constraint on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is not a bool returns without a write.
A different accepted bit for that claim is history_rewrite and leaves
the row.
A different readable bit for that claim is history_rewrite and leaves
the row.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off
it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
The returned stored bit stays off the row.
A missing claim, a refusal, a deferred claim, and an unknown claim
write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not start a runtime.
It does not store a private key.
The claim is readable.
The claim is one section 5 or section 6 constraint the check returned.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_constraint import (
    ObservationError,
    check_runtime_constraint,
)

_TABLE = "live_runtime_constraint"
_KIND = "runtime_constraint"
_CLAIMS = frozenset(
    {
        "standalone",
        "sqlite",
        "headless",
        "independent_of_klaw",
        "presence_gates_delivery",
        "witness_does_not_block",
        "mismatch_stops",
    }
)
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
CREATE TABLE IF NOT EXISTS live_runtime_constraint (
    kind TEXT NOT NULL,
    claim TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, claim)
)
"""

_INSERT = """
INSERT INTO live_runtime_constraint (
    kind, claim, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, claim, accepted, readable
FROM live_runtime_constraint
WHERE kind = ? AND claim = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_constraint table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_constraint_no_update",
        """
        CREATE TRIGGER live_runtime_constraint_no_update
        BEFORE UPDATE ON live_runtime_constraint
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_constraint_no_delete",
        """
        CREATE TRIGGER live_runtime_constraint_no_delete
        BEFORE DELETE ON live_runtime_constraint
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


def _constraint_key(accepted: dict[str, object]) -> tuple[object, ...]:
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


def store_runtime_constraint(
    conn: sqlite3.Connection,
    *,
    claim: object,
) -> dict[str, object]:
    """Store one accepted constraint claim. The same claim does not write again."""
    accepted = check_runtime_constraint(claim=claim)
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
    key = _constraint_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
