"""Store one live bouncer decision after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A decision is written only after check_bouncer_decision accepts it.
This module does not copy those rules.
The row records the kind, the identity, the room, the decision, the
reason, that it was not executed, that it is not final, and that the
row is readable.
The check returns the identity, the room, the decision, the reason,
the executed bit, and the final bit, so those stay on the row.
The executed bit is false. The check does not admit anyone.
The final bit is false. The decision is not final.
A denylist bit, an allowlist bit, a capacity bit, a sandbox bit, a
permission bit, and a default mode stay off the row.
Raw traffic, storage outside the plugin, an assumption of finality, a
cross-node claim, a SOL hold, a written balance, and a routed balance
stay off the row.
Uniqueness is the identity and the room.
The same identity and room do not write again.
A false flag does not change the row.
A whitespace identity is its own row.
A whitespace room is its own row.
A different identity is another row.
A different room is another row.
A different decision for that identity and room is history_rewrite and
leaves the row.
A different reason for that identity and room is history_rewrite and
leaves the row.
A different executed bit for that identity and room is history_rewrite
and leaves the row.
A different final bit for that identity and room is history_rewrite and
leaves the row.
A different readable bit for that identity and room is history_rewrite
and leaves the row.
A kind that is not bouncer decision returns without a write.
An identity that is missing, not a string, or empty is history_rewrite.
A room that is missing, not a string, or empty is history_rewrite.
A decision that is missing, not a string, empty, or not allow or deny
is history_rewrite.
A reason that is missing, not a string, empty, or that does not pair
with the decision is history_rewrite.
An executed bit that is missing, not a bool, or not false is
history_rewrite.
A final bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a denylist bit, an allowlist bit, a capacity bit,
a sandbox bit, a permission bit, a default mode, raw traffic, outside
storage, finality, a cross-node claim, or a SOL hold is history_rewrite.
A bad identity, a bad room, a bad mode, and a dishonest flag stay off
the row.
Raw traffic, outside storage, an assumption of finality, a cross-node
claim, a SOL hold, a written balance, and a routed balance stay off
the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not admit anyone.
It does not execute the decision.
It does not make the decision final.
It does not read, write, or generate a private key.
The claim is readable.
The decision was not executed.
It is not final.
A denylist match wins.
No sandbox is plugin_unavailable.
No permission is permission_unavailable.
There is no economic integration.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_bouncer_decision import (
    ObservationError,
    check_bouncer_decision,
)

_TABLE = "live_bouncer_decision"
_KIND = "bouncer_decision"
_PAIRS = {
    ("allow", "allowlist_match"),
    ("allow", "default_allow"),
    ("deny", "denylist_match"),
    ("deny", "capacity_limit_reached"),
    ("deny", "default_deny"),
    ("deny", "permission_unavailable"),
    ("deny", "plugin_unavailable"),
}
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "on_denylist",
    "on_allowlist",
    "over_capacity",
    "sandbox_ready",
    "permission_ready",
    "default_mode",
    "raw_traffic",
    "outside_storage",
    "assumes_final",
    "cross_node",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_bouncer_decision (
    kind TEXT NOT NULL,
    identity_id TEXT NOT NULL,
    room_id TEXT NOT NULL,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL,
    executed INTEGER NOT NULL,
    final INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, identity_id, room_id)
)
"""

_INSERT = """
INSERT INTO live_bouncer_decision (
    kind, identity_id, room_id, decision, reason, executed, final,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, identity_id, room_id, decision, reason, executed, final,
       readable
FROM live_bouncer_decision
WHERE kind = ? AND identity_id = ? AND room_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_bouncer_decision table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_bouncer_decision_no_update",
        """
        CREATE TRIGGER live_bouncer_decision_no_update
        BEFORE UPDATE ON live_bouncer_decision
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_bouncer_decision_no_delete",
        """
        CREATE TRIGGER live_bouncer_decision_no_delete
        BEFORE DELETE ON live_bouncer_decision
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


def _quiet(accepted: dict[str, object]) -> bool:
    for name in _QUIET:
        if type(accepted.get(name)) is not bool:
            return False
    return True


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _decision_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    identity_id = accepted.get("identity_id")
    if type(identity_id) is not str or identity_id == "":
        raise ObservationError("history_rewrite")
    room_id = accepted.get("room_id")
    if type(room_id) is not str or room_id == "":
        raise ObservationError("history_rewrite")
    decision = accepted.get("decision")
    if type(decision) is not str or decision == "":
        raise ObservationError("history_rewrite")
    reason = accepted.get("reason")
    if type(reason) is not str or reason == "":
        raise ObservationError("history_rewrite")
    if (decision, reason) not in _PAIRS:
        raise ObservationError("history_rewrite")
    executed = _bool_bit(accepted, "executed")
    if executed is not False:
        raise ObservationError("history_rewrite")
    final = _bool_bit(accepted, "final")
    if final is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        identity_id,
        room_id,
        decision,
        reason,
        0,
        0,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_bouncer_decision(
    conn: sqlite3.Connection,
    *,
    identity_id: object,
    room_id: object,
    on_denylist: object,
    on_allowlist: object,
    over_capacity: object,
    default_mode: object,
    sandbox_ready: object = True,
    permission_ready: object = True,
    raw_traffic: object = False,
    outside_storage: object = False,
    assumes_final: object = False,
    cross_node: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one decision. The same identity and room do not write again."""
    accepted = check_bouncer_decision(
        identity_id=identity_id,
        room_id=room_id,
        on_denylist=on_denylist,
        on_allowlist=on_allowlist,
        over_capacity=over_capacity,
        default_mode=default_mode,
        sandbox_ready=sandbox_ready,
        permission_ready=permission_ready,
        raw_traffic=raw_traffic,
        outside_storage=outside_storage,
        assumes_final=assumes_final,
        cross_node=cross_node,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _decision_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
