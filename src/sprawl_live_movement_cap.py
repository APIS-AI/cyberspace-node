"""Store one live movement cap after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A cap is written only after check_movement_cap accepts it.
This module does not copy those rules.
The row records the kind, the actor, the subject, the cap, that movement is
capped, and that the row is readable.
The check returns the actor, the subject, the cap, and the capped bit, so those
stay on the row.
The capped bit is true. Movement is capped.
An int and a float stay distinct, so the cap is text.
The override and the explicit rule stay off the row.
A silent override stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the actor, the subject, and the cap.
The same actor, subject, and cap do not write again.
A false flag does not change the row.
An explicit override does not change the row.
An explicit rule without an override does not change the row.
Those bits are not the row.
A whitespace actor is its own row.
A different actor is another row.
A different subject is another row.
A different cap is another row.
An int and a float of the same number are different rows.
The subjects are human and agent.
A different capped bit for that actor, subject, and cap is history_rewrite and
leaves the row.
A different readable bit for that actor, subject, and cap is history_rewrite
and leaves the row.
A kind that is not movement cap returns without a write.
An actor that is missing, not a string, or empty is history_rewrite.
A subject that is missing, not a string, or not a member is history_rewrite.
A cap that is missing, not an int or a float, or not positive is
history_rewrite.
A capped bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an override, an explicit rule, or a SOL hold is
history_rewrite.
A bad actor, a bad subject, an uncapped speed, a silent override, and a
dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not move the actor.
It does not store the override.
It does not store a private key.
The claim is readable.
Movement is capped.
A human and an agent are different rows.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_movement_cap import (
    ObservationError,
    check_movement_cap,
)

_TABLE = "live_movement_cap"
_KIND = "movement_cap"
_SUBJECTS = (
    "human",
    "agent",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "override",
    "explicit_rule",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_movement_cap (
    kind TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    subject TEXT NOT NULL,
    cap_kind TEXT NOT NULL,
    cap_text TEXT NOT NULL,
    capped INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, actor_id, subject, cap_kind, cap_text)
)
"""

_INSERT = """
INSERT INTO live_movement_cap (
    kind, actor_id, subject, cap_kind, cap_text, capped, readable
) VALUES (?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, actor_id, subject, cap_kind, cap_text, capped, readable
FROM live_movement_cap
WHERE kind = ? AND actor_id = ? AND subject = ?
  AND cap_kind = ? AND cap_text = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_movement_cap table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_movement_cap_no_update",
        """
        CREATE TRIGGER live_movement_cap_no_update
        BEFORE UPDATE ON live_movement_cap
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_movement_cap_no_delete",
        """
        CREATE TRIGGER live_movement_cap_no_delete
        BEFORE DELETE ON live_movement_cap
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


def _cap_parts(value: object) -> tuple[str, str]:
    if type(value) is int:
        kind = "int"
        text = str(value)
    elif type(value) is float:
        kind = "float"
        text = repr(value)
    else:
        raise ObservationError("history_rewrite")
    if not value > 0:
        raise ObservationError("history_rewrite")
    return (kind, text)


def _cap_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    actor_id = accepted.get("actor_id")
    if type(actor_id) is not str or actor_id == "":
        raise ObservationError("history_rewrite")
    subject = accepted.get("subject")
    if type(subject) is not str or subject not in _SUBJECTS:
        raise ObservationError("history_rewrite")
    cap_kind, cap_text = _cap_parts(accepted.get("cap_mps"))
    capped = _bool_bit(accepted, "capped")
    if capped is not True:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        actor_id,
        subject,
        cap_kind,
        cap_text,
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
        (key[0], key[1], key[2], key[3], key[4]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_movement_cap(
    conn: sqlite3.Connection,
    *,
    actor_id: object,
    subject: object,
    cap_mps: object,
    override: object = False,
    explicit_rule: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one cap. The same actor, subject, and cap do not write again."""
    accepted = check_movement_cap(
        actor_id=actor_id,
        subject=subject,
        cap_mps=cap_mps,
        override=override,
        explicit_rule=explicit_rule,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _cap_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
