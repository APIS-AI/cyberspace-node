"""Store one live ALH revocation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A revocation is written only after check_alh_revocation accepts it.
This module does not copy those rules.
The row records the kind, the subject, the scope, the timing, the explicit
bit, and that the row is readable.
The check returns the subject, the scope, the timing, and the explicit bit,
so those stay on the row.
The explicit bit is true.
The revocation is explicit.
The scopes are creator_key, manifest, portable_logic, backend, and
version_line.
The timings are hard_fail, next_load, next_refresh, and advisory.
A public network stays off the row.
A forever bit stays off the row.
A family kill stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the subject, the scope, and the timing.
The same subject, scope, and timing do not write again.
A public network revocation does not write again.
A private network revocation does not write again.
A family kill on a version line does not write again.
A false flag does not change the row.
Those bits are not the row.
A subject id of only spaces is stored as given.
An empty subject is not a row.
A scope that is not one of the five is not a row.
A timing that is not one of the four is not a row.
A different subject is another row.
A different scope is another row.
A different timing is another row.
A different explicit bit for that subject, scope, and timing is history_rewrite
and leaves the row.
A different readable bit for that subject, scope, and timing is history_rewrite
and leaves the row.
A kind that is not an ALH revocation returns without a write.
A subject that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A scope that is missing, not a string, or not one of the five is
history_rewrite.
A timing that is missing, not a string, or not one of the four is
history_rewrite.
An explicit bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a public network, a forever bit, a family kill, a balance,
or a SOL hold is history_rewrite when that value is not false.
A missing public network still records the row.
A missing family kill still records the row.
A bad subject, a bad scope, a bad timing, an advisory public network, a
revocation that continues, a family kill, and a dishonest flag stay off the
row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not revoke an artifact.
It does not store a public network.
It does not store a forever bit.
It does not store a family kill.
It does not store a private key.
The claim is readable.
The revocation is explicit.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_revocation import (
    ObservationError,
    check_alh_revocation,
)

_TABLE = "live_alh_revocation"
_KIND = "alh_revocation"
_SCOPES = (
    "creator_key",
    "manifest",
    "portable_logic",
    "backend",
    "version_line",
)
_TIMINGS = (
    "hard_fail",
    "next_load",
    "next_refresh",
    "advisory",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "public_network",
    "continues_forever",
    "kills_family",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_revocation (
    kind TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    timing TEXT NOT NULL,
    explicit INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, subject_id, scope, timing)
)
"""

_INSERT = """
INSERT INTO live_alh_revocation (
    kind, subject_id, scope, timing, explicit, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, subject_id, scope, timing, explicit, readable
FROM live_alh_revocation
WHERE kind = ? AND subject_id = ? AND scope = ? AND timing = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_revocation table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_revocation_no_update",
        """
        CREATE TRIGGER live_alh_revocation_no_update
        BEFORE UPDATE ON live_alh_revocation
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_revocation_no_delete",
        """
        CREATE TRIGGER live_alh_revocation_no_delete
        BEFORE DELETE ON live_alh_revocation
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


def _member(value: object, allowed: tuple[str, ...]) -> str:
    if type(value) is not str or value not in allowed:
        raise ObservationError("history_rewrite")
    return value


def _revocation_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    subject_id = _subject(accepted.get("subject_id"))
    scope = _member(accepted.get("scope"), _SCOPES)
    timing = _member(accepted.get("timing"), _TIMINGS)
    _true_bit(accepted, "explicit")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        subject_id,
        scope,
        timing,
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
        (key[0], key[1], key[2], key[3]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_alh_revocation(
    conn: sqlite3.Connection,
    *,
    subject_id: object,
    scope: object,
    timing: object,
    public_network: object = True,
    continues_forever: object = False,
    kills_family: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one revocation. The same subject, scope, and timing do not write again."""
    accepted = check_alh_revocation(
        subject_id=subject_id,
        scope=scope,
        timing=timing,
        public_network=public_network,
        continues_forever=continues_forever,
        kills_family=kills_family,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _revocation_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
