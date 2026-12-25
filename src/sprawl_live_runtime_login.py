"""Store one live runtime login step after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A step is written only after check_runtime_login accepts it.
This module does not copy those rules.
The check returns the accepted bit, the step, and stored false.
The accepted bit and the step stay on the row.
stored false still records the row.
It is the check's own return, so the store does not treat it as
history_rewrite.
The row does not have a stored column.
The check does not return a kind, a readable bit, identity_resolved,
replay_protected, manifest_filtered, or delivers_room_events.
Those bools stay off the row.
The row records the kind, the step, the accepted bit, and that the row
is readable.
The kind is runtime_login.
The accepted bit is true.
Section 3 is identity resolution and login and session activation.
The steps are resolve, challenge, activate, and manifest.
Login is challenge and response.
A successful login produces a session.
Replay protection is mandatory on activation.
The manifest is permission-filtered.
Login alone does not deliver room events.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
A token stays off the row.
Uniqueness is the step.
Those four steps are four rows.
The same step does not write again.
A different replay bit or filter bit for the same step is not another row.
A different accepted bit for that step is history_rewrite and leaves the
row.
A different readable bit for that step is history_rewrite and leaves the
row.
The check uses type identity on the step.
A string subclass is not a string.
An empty step, a step that is not a string, and a string subclass of a
step are step_missing.
That refusal is checked before the bools.
An empty step is step_missing even when a bool is not an exact bool.
None is step_missing.
The store does not add a stricter input rule.
A bool that is not exactly True and not exactly False is dishonest_claim.
The order is identity_resolved, then replay_protected, then
manifest_filtered, then delivers_room_events.
A bad identity is dishonest_claim even when the step is unknown and even
when room delivery is true.
A trust bit of 1 or 0 is dishonest_claim.
A string bool is dishonest_claim.
An unknown step is step_unknown after the bools are exact.
An unknown step with room delivery true is step_unknown, not
login_not_delivery.
A known step with room delivery true is login_not_delivery, even when the
identity is unresolved.
An unresolved identity is identity_unresolved after room delivery is false.
Activate with an unresolved identity and replay open is
identity_unresolved, not replay_open.
Activate with replay false is replay_open after the identity is resolved
and room delivery is false.
A manifest that is not filtered is unfiltered_manifest after those same
gates.
Resolve and challenge accept replay false and an unfiltered manifest.
Activate accepts an unfiltered manifest when replay is protected.
A manifest accepts replay false when the manifest is filtered.
The check returns the step it was given and stored false.
A returned step that is missing, not a string, empty, a string subclass,
or not one of the four is history_rewrite.
A string subclass is not a string on the row.
A kind that is not runtime login returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime login returns without a
write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime login is history_rewrite.
A plain kind of runtime login on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names identity_resolved, replay_protected,
manifest_filtered, delivers_room_events, a token, a balance, a SOL hold,
an internal economy, or plugin object semantics is history_rewrite when
that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A missing step, a dishonest claim, an unknown step, room delivery, an
unresolved identity, an open replay, and an unfiltered manifest write
nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not log anyone in.
It does not issue a token.
It does not store a private key.
The claim is readable.
The step is one section 3 login step.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_login import (
    ObservationError,
    check_runtime_login,
)

_TABLE = "live_runtime_login"
_KIND = "runtime_login"
_STEPS = frozenset({"resolve", "challenge", "activate", "manifest"})
_CLOSED = (
    "identity_resolved",
    "replay_protected",
    "manifest_filtered",
    "delivers_room_events",
    "token",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_runtime_login (
    kind TEXT NOT NULL,
    step TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, step)
)
"""

_INSERT = """
INSERT INTO live_runtime_login (
    kind, step, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, step, accepted, readable
FROM live_runtime_login
WHERE kind = ? AND step = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_login table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_login_no_update",
        """
        CREATE TRIGGER live_runtime_login_no_update
        BEFORE UPDATE ON live_runtime_login
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_login_no_delete",
        """
        CREATE TRIGGER live_runtime_login_no_delete
        BEFORE DELETE ON live_runtime_login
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


def _step_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    step = accepted.get("step")
    if type(step) is not str or step not in _STEPS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        step,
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


def store_runtime_login(
    conn: sqlite3.Connection,
    *,
    step: object,
    identity_resolved: object,
    replay_protected: object,
    manifest_filtered: object,
    delivers_room_events: object,
) -> dict[str, object]:
    """Store one accepted step. The same step does not write again."""
    accepted = check_runtime_login(
        step=step,
        identity_resolved=identity_resolved,
        replay_protected=replay_protected,
        manifest_filtered=manifest_filtered,
        delivers_room_events=delivers_room_events,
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
    key = _step_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
