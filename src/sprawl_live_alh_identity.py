"""Store one live ALH identity after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An identity is written only after check_alh_identity accepts it.
This module does not copy those rules.
The row records the kind, the manifest hash, the scope, the revoked bit,
the answered bit, and that the row is readable.
The check returns the manifest hash, the scope, the revoked bit, and the
answered bit, so those stay on the row.
The answered bit is true.
An answer names one scope.
The scopes are the creator key, the manifest, the backend, and the family.
The portable hash stays off the row.
The backend hash stays off the row.
The creator key stays off the row.
The bundle version stays off the row.
A presented artifact stays off the row.
An executed artifact stays off the row.
A rejected artifact stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the manifest hash and the scope.
The same hash and scope do not write again.
An executed artifact does not write again.
A rejected artifact does not write again.
A presented artifact does not write again.
A different portable hash does not write again.
A different backend hash does not write again.
A different creator key does not write again.
A different bundle version does not write again.
A false flag does not change the row.
Those bits are not the row.
A manifest hash of only spaces is stored as given.
An empty hash is not a row.
A different manifest hash is another row.
A different scope is another row.
A different revoked bit for that hash and scope is history_rewrite and
leaves the row.
A different answered bit for that hash and scope is history_rewrite and
leaves the row.
A different readable bit for that hash and scope is history_rewrite and
leaves the row.
A kind that is not an ALH identity returns without a write.
A manifest hash that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A scope that is missing, not a string, or not one of the four is
history_rewrite.
A revoked bit that is missing or not a bool is history_rewrite.
An answered bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a portable hash, a backend hash, a creator key, a bundle
version, a presented bit, an executed bit, a rejected bit, a balance, or a
SOL hold is history_rewrite when that value is not false.
A missing portable hash still records the row.
A missing presented bit still records the row.
A bad identity, a bad scope, no artifact, and a dishonest flag stay off the
row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide which artifact ran.
It does not store a portable hash.
It does not store a backend hash.
It does not store a creator key.
It does not store a bundle version.
It does not store a presented bit.
It does not store an executed bit.
It does not store a rejected bit.
It does not store a private key.
The claim is readable.
The answer is recorded.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_identity import (
    ObservationError,
    check_alh_identity,
)

_TABLE = "live_alh_identity"
_KIND = "alh_identity"
_SCOPES = ("creator_key", "manifest", "backend", "family")
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "portable_hash",
    "backend_hash",
    "creator_key_id",
    "bundle_version",
    "presented",
    "executed",
    "rejected",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_identity (
    kind TEXT NOT NULL,
    manifest_hash TEXT NOT NULL,
    scope TEXT NOT NULL,
    revoked INTEGER NOT NULL,
    answered INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, manifest_hash, scope)
)
"""

_INSERT = """
INSERT INTO live_alh_identity (
    kind, manifest_hash, scope, revoked, answered, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, manifest_hash, scope, revoked, answered, readable
FROM live_alh_identity
WHERE kind = ? AND manifest_hash = ? AND scope = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_identity table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_identity_no_update",
        """
        CREATE TRIGGER live_alh_identity_no_update
        BEFORE UPDATE ON live_alh_identity
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_identity_no_delete",
        """
        CREATE TRIGGER live_alh_identity_no_delete
        BEFORE DELETE ON live_alh_identity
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


def _hash(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _scope(value: object) -> str:
    if type(value) is not str or value not in _SCOPES:
        raise ObservationError("history_rewrite")
    return value


def _revoked_bit(accepted: dict[str, object]) -> int:
    value = _bool_bit(accepted, "revoked")
    if value:
        return 1
    return 0


def _identity_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    manifest_hash = _hash(accepted.get("manifest_hash"))
    scope = _scope(accepted.get("scope"))
    revoked = _revoked_bit(accepted)
    _true_bit(accepted, "answered")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        manifest_hash,
        scope,
        revoked,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_alh_identity(
    conn: sqlite3.Connection,
    *,
    manifest_hash: object,
    portable_hash: object,
    backend_hash: object,
    creator_key_id: object,
    bundle_version: object,
    presented: object,
    executed: object,
    rejected: object,
    revoked: object,
    scope: object,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one identity. The same hash and scope do not write again."""
    accepted = check_alh_identity(
        manifest_hash=manifest_hash,
        portable_hash=portable_hash,
        backend_hash=backend_hash,
        creator_key_id=creator_key_id,
        bundle_version=bundle_version,
        presented=presented,
        executed=executed,
        rejected=rejected,
        revoked=revoked,
        scope=scope,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _identity_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
