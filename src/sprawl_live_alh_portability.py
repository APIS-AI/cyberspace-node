"""Store one live ALH portability claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A portability claim is written only after check_alh_portability accepts it.
This module does not copy those rules.
The row records the kind, the bundle, the backend, the backend-neutral bit, the
premium-baseline bit, and that the row is readable.
The check returns the bundle, the backend, the backend-neutral bit, and the
premium-baseline bit, so those stay on the row.
The backend-neutral bit is true.
The claim is backend neutral.
The premium-baseline bit is false.
Premium is not the baseline.
The backends are cuda, cpu, metal, webgpu, and other.
Many backends stay off the row.
A host choice stays off the row.
A kept fallback stays off the row.
A CUDA protocol bit stays off the row.
A premium requirement stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the bundle and the backend.
The same bundle and backend do not write again.
A CUDA claim does not write again.
A false flag does not change the row.
Those bits are not the row.
A bundle id of only spaces is stored as given.
An empty bundle is not a row.
A backend that is not one of the five is not a row.
A different bundle is another row.
A different backend is another row.
A different backend-neutral bit for that bundle and backend is history_rewrite
and leaves the row.
A different premium-baseline bit for that bundle and backend is history_rewrite
and leaves the row.
A different readable bit for that bundle and backend is history_rewrite and
leaves the row.
A kind that is not an ALH portability claim returns without a write.
A bundle that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A backend that is missing, not a string, or not one of the five is
history_rewrite.
A backend-neutral bit that is missing, not a bool, or not true is
history_rewrite.
A premium-baseline bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names many backends, a host choice, a kept fallback, a CUDA
protocol bit, a premium requirement, a balance, or a SOL hold is
history_rewrite when that value is not false.
A missing many-backends bit still records the row.
A missing CUDA protocol bit still records the row.
A bad bundle, a bad backend, one backend, a bundle that chooses, a dropped
fallback, CUDA as the protocol, a premium baseline, and a dishonest flag stay
off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not choose a backend.
It does not store many backends.
It does not store a host choice.
It does not store a kept fallback.
It does not store a CUDA protocol bit.
It does not store a premium requirement.
It does not store a private key.
The claim is readable.
The claim is backend neutral.
Premium is not the baseline.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_portability import (
    ObservationError,
    check_alh_portability,
)

_TABLE = "live_alh_portability"
_KIND = "alh_portability"
_BACKENDS = (
    "cuda",
    "cpu",
    "metal",
    "webgpu",
    "other",
)
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "many_backends",
    "host_chooses",
    "reject_backend_keep_fallback",
    "cuda_is_protocol",
    "premium_required",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_portability (
    kind TEXT NOT NULL,
    bundle_id TEXT NOT NULL,
    backend TEXT NOT NULL,
    backend_neutral INTEGER NOT NULL,
    premium_baseline INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, bundle_id, backend)
)
"""

_INSERT = """
INSERT INTO live_alh_portability (
    kind, bundle_id, backend, backend_neutral, premium_baseline, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, bundle_id, backend, backend_neutral, premium_baseline, readable
FROM live_alh_portability
WHERE kind = ? AND bundle_id = ? AND backend = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_portability table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_portability_no_update",
        """
        CREATE TRIGGER live_alh_portability_no_update
        BEFORE UPDATE ON live_alh_portability
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_portability_no_delete",
        """
        CREATE TRIGGER live_alh_portability_no_delete
        BEFORE DELETE ON live_alh_portability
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


def _bundle(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _member(value: object, allowed: tuple[str, ...]) -> str:
    if type(value) is not str or value not in allowed:
        raise ObservationError("history_rewrite")
    return value


def _portability_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    bundle_id = _bundle(accepted.get("bundle_id"))
    backend = _member(accepted.get("backend"), _BACKENDS)
    _true_bit(accepted, "backend_neutral")
    _false_bit(accepted, "premium_baseline")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        bundle_id,
        backend,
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


def store_alh_portability(
    conn: sqlite3.Connection,
    *,
    bundle_id: object,
    backend: object,
    many_backends: object = True,
    host_chooses: object = True,
    reject_backend_keep_fallback: object = True,
    cuda_is_protocol: object = False,
    premium_required: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one portability claim. The same bundle and backend do not write again."""
    accepted = check_alh_portability(
        bundle_id=bundle_id,
        backend=backend,
        many_backends=many_backends,
        host_chooses=host_chooses,
        reject_backend_keep_fallback=reject_backend_keep_fallback,
        cuda_is_protocol=cuda_is_protocol,
        premium_required=premium_required,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _portability_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
