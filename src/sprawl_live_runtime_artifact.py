"""Store one live runtime artifact claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_artifact accepts it.
This module does not copy those rules.
The check returns the accepted bit, the action, and stored false.
A missing stored bit still records the row.
The row does not have a stored column.
The check does not return a kind or a readable bit.
Those stay off the returned dict.
The row records the kind, the action, the accepted bit, and that the row
is readable.
The kind on the row is runtime_artifact.
The action column is action.
The accepted bit is true.
Section 3 Artifact Coordination is the runtime artifact claim.
Artifacts are shared room objects.
Artifact edits are single-writer.
Lock acquisition is explicit.
Lock release is explicit or timeout-based.
Collaboration is not implied by room presence.
Accepted actions are share, inspect, acquire_lock, release_lock,
release_timeout, and write.
Those six actions are six rows.
Uniqueness is the action.
The same action does not write again, including when lock_held differs
and the check still accepts it.
lock_held stays off the row.
presence_implies_write stays off the row.
Share, inspect, acquire_lock, release_lock, and release_timeout are rows
when presence_implies_write is false, whether lock_held is true or false.
Write is a row only when lock_held is true and presence_implies_write is
false.
The check returns stored false on an accepted claim.
A stored bit that is false still records the row.
A stored bit that is true is history_rewrite.
A stored bit that is not a bool returns without a write.
An empty action or an action that is not a string is action_missing.
That is checked first.
A string subclass of an empty action is action_missing.
A bit that is not exactly True and not exactly False is dishonest_claim.
The order of the bits is lock_held, then presence_implies_write.
An action that is not one of the six is action_unknown.
presence_implies_write true is presence_not_write.
Write with lock_held false is single_writer.
Those are not rows.
The order is action_missing, then dishonest_claim for lock_held, then
dishonest_claim for presence_implies_write, then action_unknown, then
presence_not_write, then single_writer.
A bad lock bit is dishonest_claim even when the action is unknown and
even when presence is bad.
A bad presence bit is dishonest_claim even when the action is unknown.
An unknown action with presence true is action_unknown, not
presence_not_write.
Write with presence true and lock false is presence_not_write, not
single_writer.
Write with presence false and lock false is single_writer.
The check uses isinstance on the action.
A string subclass is a string for the check.
A string subclass of an accepted action passes the check, and the
returned action is that subclass.
A returned action that is a string subclass is history_rewrite.
It is not a row.
The store does not add a stricter input rule.
A string subclass of an unknown action is action_unknown.
The check returns the action it was given and stored false.
A returned action that is missing, not a string, empty, a string
subclass, or not one of the six actions is history_rewrite.
Changing the result action to another word, including runtime_artifact,
is history_rewrite.
It does not return without a write.
A plain action of share, inspect, acquire_lock, release_lock,
release_timeout, or write is that row.
A kind that is not runtime artifact returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime artifact returns without
a write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime artifact is history_rewrite.
A plain kind of runtime artifact on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A different accepted bit for that action is history_rewrite and leaves
the row.
A different readable bit for that action is history_rewrite and leaves
the row.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
lock_held and presence_implies_write on the result stay off the row.
The returned stored bit stays off the row.
A missing action, a dishonest claim, an unknown action, presence that
implies a write, and a write without the lock write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not lock, write, or store an artifact.
It does not store a private key.
The claim is readable.
The action is one section 3 artifact action.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_artifact import (
    ObservationError,
    check_runtime_artifact,
)

_TABLE = "live_runtime_artifact"
_KIND = "runtime_artifact"
_ACTIONS = frozenset(
    {
        "share",
        "inspect",
        "acquire_lock",
        "release_lock",
        "release_timeout",
        "write",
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
CREATE TABLE IF NOT EXISTS live_runtime_artifact (
    kind TEXT NOT NULL,
    action TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, action)
)
"""

_INSERT = """
INSERT INTO live_runtime_artifact (
    kind, action, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, action, accepted, readable
FROM live_runtime_artifact
WHERE kind = ? AND action = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_artifact table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_artifact_no_update",
        """
        CREATE TRIGGER live_runtime_artifact_no_update
        BEFORE UPDATE ON live_runtime_artifact
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_artifact_no_delete",
        """
        CREATE TRIGGER live_runtime_artifact_no_delete
        BEFORE DELETE ON live_runtime_artifact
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


def _artifact_key(accepted: dict[str, object]) -> tuple[object, ...]:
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


def store_runtime_artifact(
    conn: sqlite3.Connection,
    *,
    action: object,
    lock_held: object,
    presence_implies_write: object,
) -> dict[str, object]:
    """Store one accepted artifact action. The same action does not write again."""
    accepted = check_runtime_artifact(
        action=action,
        lock_held=lock_held,
        presence_implies_write=presence_implies_write,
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
    key = _artifact_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
