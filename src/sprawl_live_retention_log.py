"""Store one live retention-log claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_retention_log accepts it.
This module does not copy those rules.
The row records the kind, the purpose, that the log is minimized, and that
the row is readable.
The check returns the purpose and the minimized bit, so those stay on the
row.
The plaintext flag, the blind-identity flag, the ciphertext-dump flag, the
IP-identity flag, the debug flags, the abuse-bound flags, and the indefinite
flag stay off the row.
Uniqueness is the purpose.
There are three accepted rows.
The same purpose does not write again.
A bounded debug on a purpose is the same row as that purpose without debug.
A bounded abuse is the abuse row.
A different minimized bit or readable bit for that purpose is history_rewrite
and leaves the row.
A kind that is not a retention log returns without a write.
A purpose that is missing, empty, or not health, abuse, or application is
history_rewrite.
A minimized bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is not true is history_rewrite.
A result that keeps a plaintext direct message, a blind identity correlation,
a ciphertext dump, a stable IP-identity pair, an indefinite log, a debug
flag, or an abuse bound is history_rewrite.
A plaintext direct message, a blind identity correlation, a ciphertext dump,
a stable IP-identity pair, an indefinite log, an unbounded debug, an
unbounded abuse, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not keep a direct message.
It does not keep an IP address.
It does not read, write, or generate a private key.
A health log, an application log, and a narrow time-bounded abuse log are
the only rows.
"""

from __future__ import annotations

import sqlite3

from sprawl_retention_log import (
    ObservationError,
    check_retention_log,
)

_TABLE = "live_retention_log"
_KIND = "retention_log"
_PURPOSES = frozenset(("health", "abuse", "application"))
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "plaintext_dm",
    "blind_identity_correlation",
    "raw_ciphertext_dump",
    "stable_ip_identity_pair",
    "debug_explicit",
    "debug_time_bounded",
    "abuse_narrow",
    "abuse_time_bounded",
    "indefinite",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_retention_log (
    kind TEXT NOT NULL,
    purpose TEXT NOT NULL,
    minimized INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, purpose)
)
"""

_INSERT = """
INSERT INTO live_retention_log (
    kind, purpose, minimized, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, purpose, minimized, readable
FROM live_retention_log
WHERE kind = ? AND purpose = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_retention_log table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_retention_log_no_update",
        """
        CREATE TRIGGER live_retention_log_no_update
        BEFORE UPDATE ON live_retention_log
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_retention_log_no_delete",
        """
        CREATE TRIGGER live_retention_log_no_delete
        BEFORE DELETE ON live_retention_log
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


def _log_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    purpose = accepted.get("purpose")
    if type(purpose) is not str or purpose not in _PURPOSES:
        raise ObservationError("history_rewrite")
    minimized = _bool_bit(accepted, "minimized")
    readable = _bool_bit(accepted, "readable")
    if minimized is not True:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, purpose, 1, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_retention_log(
    conn: sqlite3.Connection,
    *,
    purpose: object,
    plaintext_dm: object = False,
    blind_identity_correlation: object = False,
    raw_ciphertext_dump: object = False,
    stable_ip_identity_pair: object = False,
    debug_explicit: object = False,
    debug_time_bounded: object = False,
    abuse_narrow: object = False,
    abuse_time_bounded: object = False,
    indefinite: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same purpose does not write again."""
    accepted = check_retention_log(
        purpose=purpose,
        plaintext_dm=plaintext_dm,
        blind_identity_correlation=blind_identity_correlation,
        raw_ciphertext_dump=raw_ciphertext_dump,
        stable_ip_identity_pair=stable_ip_identity_pair,
        debug_explicit=debug_explicit,
        debug_time_bounded=debug_time_bounded,
        abuse_narrow=abuse_narrow,
        abuse_time_bounded=abuse_time_bounded,
        indefinite=indefinite,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _log_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
