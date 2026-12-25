"""Store one live runtime duty after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A duty is written only after check_runtime_duty accepts it.
This module does not copy those rules.
The check returns the accepted bit and the duty, so those stay on the row.
The check does not return a kind, a readable bit, or a stored bit.
The row records the kind, the duty, the accepted bit, and that the row
is readable.
The kind is runtime_duty.
The accepted bit is true.
Section 1 is the runtime duty.
The duty is session_login, room_lifecycle, participant_membership,
message_routing, object_registration, position_tracking,
artifact_registration, artifact_lock, or room_archival.
Rendering, world_rules, prompt_logic, client_ux, internal_balance, and
stream_federation are not_responsible.
commerce_account, commerce_credit, commerce_transfer, and
commerce_escrow are retired_ledger.
They are not rows.
An unknown duty is duty_unknown.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the duty.
Those nine duties are nine rows.
The same duty does not write again.
A different duty is another row.
A different accepted bit for that duty is history_rewrite and leaves the
row.
A different readable bit for that duty is history_rewrite and leaves the
row.
The check uses isinstance on the duty.
A string subclass is a string for the check.
An empty duty, including a string subclass of an empty duty, is
duty_missing.
A duty that is not a string is duty_missing.
None, 0, and True are duty_missing.
That refusal is checked before the sets.
A string subclass of an accepted duty passes the check, and the returned
duty is that subclass.
A returned duty that is a string subclass is history_rewrite.
It is not a row.
The store does not add a stricter input rule.
A string subclass of rendering is not_responsible, not duty_missing.
A string subclass of commerce_account is retired_ledger.
A string subclass of an unknown duty is duty_unknown.
A case-different session_login is duty_unknown.
A duty of only spaces is duty_unknown.
Accepted is checked before not_responsible.
not_responsible is checked before retired_ledger.
retired_ledger is checked before duty_unknown.
internal_balance is not_responsible.
It is not the retired ledger.
The check returns the duty it was given when the duty is accepted.
A returned duty that is missing, not a string, empty, or not one of the
nine is history_rewrite.
A string subclass is not a string on the row.
A kind that is not runtime duty returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime duty returns without a
write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime duty is history_rewrite.
A plain kind of runtime duty on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, an internal economy, or
plugin object semantics is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
This store does not add a dishonest_claim rule the check does not have.
A missing duty, a duty the runtime is not responsible for, a retired
ledger duty, and an unknown duty write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not log a session, route a message, register an object, or
archive a room.
Commerce account, credit, transfer, and escrow are the retired ledger.
It does not store a private key.
The claim is readable.
The duty is one section 1 runtime duty.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_duty import (
    ObservationError,
    check_runtime_duty,
)

_TABLE = "live_runtime_duty"
_KIND = "runtime_duty"
_DUTIES = frozenset(
    {
        "session_login",
        "room_lifecycle",
        "participant_membership",
        "message_routing",
        "object_registration",
        "position_tracking",
        "artifact_registration",
        "artifact_lock",
        "room_archival",
    }
)
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_runtime_duty (
    kind TEXT NOT NULL,
    duty TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, duty)
)
"""

_INSERT = """
INSERT INTO live_runtime_duty (
    kind, duty, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, duty, accepted, readable
FROM live_runtime_duty
WHERE kind = ? AND duty = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_duty table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_duty_no_update",
        """
        CREATE TRIGGER live_runtime_duty_no_update
        BEFORE UPDATE ON live_runtime_duty
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_duty_no_delete",
        """
        CREATE TRIGGER live_runtime_duty_no_delete
        BEFORE DELETE ON live_runtime_duty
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


def _duty_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    duty = accepted.get("duty")
    if type(duty) is not str or duty not in _DUTIES:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        duty,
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


def store_runtime_duty(
    conn: sqlite3.Connection,
    *,
    duty: object,
) -> dict[str, object]:
    """Store one accepted duty. The same duty does not write again."""
    accepted = check_runtime_duty(duty=duty)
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
    key = _duty_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
