"""Store one live ALH role after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A role is written only after check_alh_role accepts it.
This module does not copy those rules.
The row records the kind, the subject, the execution contract, the hardware
bit, and that the row is readable.
The check returns the subject, the execution contract, and the hardware bit,
so those stay on the row.
The execution contract is true.
Executable object logic stays inside that contract.
The hardware bit is true.
The role is hardware agnostic.
A world engine stays off the row.
A marketplace stays off the row.
A hardware lock stays off the row.
Logic outside the contract stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the subject.
The same subject does not write again.
A false flag does not change the row.
Those bits are not the row.
A subject id of only spaces is stored as given.
An empty subject is not a row.
A different subject is another row.
A different contract bit for that subject is history_rewrite and leaves the row.
A different hardware bit for that subject is history_rewrite and leaves the row.
A different readable bit for that subject is history_rewrite and leaves the row.
A kind that is not an ALH role returns without a write.
A subject that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A contract bit that is missing, not a bool, or not true is history_rewrite.
A hardware bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a world engine, a marketplace, a hardware lock, logic
outside the contract, a balance, or a SOL hold is history_rewrite when that
value is not false.
A missing world engine still records the row.
A missing marketplace still records the row.
A bad subject, a world engine, a marketplace, a hardware lock, logic outside
the contract, and a dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not make the role a world engine.
It does not make the role a marketplace.
It does not lock the role to hardware.
It does not run logic outside the contract.
It does not store a world engine.
It does not store a marketplace.
It does not store a hardware lock.
It does not store a private key.
The claim is readable.
The execution contract is true.
The role is hardware agnostic.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_role import (
    ObservationError,
    check_alh_role,
)

_TABLE = "live_alh_role"
_KIND = "alh_role"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "world_engine",
    "marketplace",
    "hardware_locked",
    "outside_contract",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_role (
    kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    execution_contract INTEGER NOT NULL,
    hardware_agnostic INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, subject_id)
)
"""

_INSERT = """
INSERT INTO live_alh_role (
    kind, subject_id, execution_contract, hardware_agnostic, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, subject_id, execution_contract, hardware_agnostic, readable
FROM live_alh_role
WHERE kind = ? AND subject_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_role table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_role_no_update",
        """
        CREATE TRIGGER live_alh_role_no_update
        BEFORE UPDATE ON live_alh_role
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_role_no_delete",
        """
        CREATE TRIGGER live_alh_role_no_delete
        BEFORE DELETE ON live_alh_role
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


def _subject(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _role_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    subject_id = _subject(accepted.get("subject_id"))
    _true_bit(accepted, "execution_contract")
    _true_bit(accepted, "hardware_agnostic")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        subject_id,
        1,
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


def store_alh_role(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    world_engine: object = False,
    marketplace: object = False,
    hardware_locked: object = False,
    outside_contract: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one role. The same subject does not write again."""
    accepted = check_alh_role(
        subject_id=subject_id,
        world_engine=world_engine,
        marketplace=marketplace,
        hardware_locked=hardware_locked,
        outside_contract=outside_contract,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _role_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
