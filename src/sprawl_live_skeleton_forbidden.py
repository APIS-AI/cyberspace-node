"""Store one live skeleton forbidden field after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A forbidden field is written only after check_skeleton_forbidden accepts it.
This module does not copy those rules.
The row records the kind, the shard, the field, the ignored bit, the
authoritative bit, and that the row is readable.
The check returns the shard, the field, the ignored bit, and the authoritative
bit, so those stay on the row.
The ignored bit is true.
The field is ignored.
skeleton.json must not carry a render budget.
The authoritative bit is false.
The field is not authoritative.
A present bit stays off the row.
Present true and present false are the same row.
A budget use stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the shard and the field.
The same shard and field do not write again.
The field is stored as given.
A case-different field is another row.
A marker field is another row.
A present bit does not change the row.
A false budget bit does not change the row.
Those bits are not the row.
A shard id of only spaces is stored as given.
An empty shard is not a row.
An empty field is not a row.
A field of only spaces is not a row.
A field that is not a cost field is not a row.
A different shard is another row.
A different field is another row.
A different ignored bit for that shard and field is history_rewrite and leaves
the row.
A different authoritative bit for that shard and field is history_rewrite and
leaves the row.
A different readable bit for that shard and field is history_rewrite and leaves
the row.
A kind that is not a skeleton forbidden field returns without a write.
A shard that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A field that is missing, not a string, or empty is history_rewrite.
An ignored bit that is missing, not a bool, or not true is history_rewrite.
An authoritative bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a present bit, a budget use, a balance, or a SOL hold is
history_rewrite when that value is not false.
A missing present bit still records the row.
A missing budget use still records the row.
A bad shard, a bad field, a field that is not a cost field, a trusted cost, a
budget use, and a dishonest flag stay off the row.
A string subclass shard is bad_shard and is not a row.
A string subclass field is bad_field and is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a field is forbidden.
It does not store a present bit.
It does not store a budget use.
It does not store a private key.
The claim is readable.
The field is ignored.
The field is not authoritative.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_forbidden import (
    ObservationError,
    check_skeleton_forbidden,
)

_TABLE = "live_skeleton_forbidden"
_KIND = "skeleton_forbidden"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "present",
    "used_for_budget",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_forbidden (
    kind TEXT NOT NULL,
    shard_id TEXT NOT NULL,
    field TEXT NOT NULL,
    ignored INTEGER NOT NULL,
    authoritative INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, shard_id, field)
)
"""

_INSERT = """
INSERT INTO live_skeleton_forbidden (
    kind, shard_id, field, ignored, authoritative, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, shard_id, field, ignored, authoritative, readable
FROM live_skeleton_forbidden
WHERE kind = ? AND shard_id = ? AND field = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_forbidden table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_forbidden_no_update",
        """
        CREATE TRIGGER live_skeleton_forbidden_no_update
        BEFORE UPDATE ON live_skeleton_forbidden
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_forbidden_no_delete",
        """
        CREATE TRIGGER live_skeleton_forbidden_no_delete
        BEFORE DELETE ON live_skeleton_forbidden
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


def _true_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not True:
        raise ObservationError("history_rewrite")
    return value


def _false_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not False:
        raise ObservationError("history_rewrite")
    return value


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _forbidden_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    shard_id = _text(accepted.get("shard_id"))
    field = _text(accepted.get("field"))
    _true_bit(accepted, "ignored")
    _false_bit(accepted, "authoritative")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        shard_id,
        field,
        1,
        0,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_skeleton_forbidden(
    conn: sqlite3.Connection,
    *,
    shard_id: object,
    field: object,
    present: object = True,
    ignored: object = True,
    used_for_budget: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one forbidden field. The same shard and field do not write again."""
    accepted = check_skeleton_forbidden(
        shard_id=shard_id,
        field=field,
        present=present,
        ignored=ignored,
        used_for_budget=used_for_budget,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _forbidden_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
