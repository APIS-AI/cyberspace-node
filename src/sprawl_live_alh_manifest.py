"""Store one live ALH manifest after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A manifest is written only after check_alh_manifest accepts it.
This module does not copy those rules.
The row records the kind, the bundle, the first-object bit, and that the row
is readable.
The check returns the bundle and the first-object bit, so those stay on the row.
The first object is true.
The manifest is the first object.
An anonymous claim stays off the row.
An anonymous blob stays off the row.
The version stays off the row.
The creator key stays off the row.
The artifact class stays off the row.
The affordance class stays off the row.
The input subscription stays off the row.
The budget request stays off the row.
The fallback mode stays off the row.
The portable logic hash stays off the row.
The backend artifact hash stays off the row.
The created time stays off the row.
The signature stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the bundle.
The same bundle does not write again.
A different version does not write again.
A different creator key does not write again.
A different hash does not write again.
A different created time does not write again.
A false flag does not change the row.
A present signature does not change the row.
Those bits are not the row.
A bundle id of only spaces is stored as given.
An empty bundle is not a row.
A different bundle is another row.
A different first-object bit for that bundle is history_rewrite and leaves the row.
A different readable bit for that bundle is history_rewrite and leaves the row.
A kind that is not an ALH manifest returns without a write.
A bundle that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A first-object bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names an anonymous claim, an anonymous blob, a balance, or a SOL
hold is history_rewrite when that value is not false.
A missing anonymous claim still records the row.
A bad manifest, an unsigned manifest, an anonymous blob, and a dishonest flag
stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not sign a manifest.
It does not store a key.
It does not store a hash.
It does not store a version.
It does not store a signature.
It does not store an anonymous claim.
It does not store a private key.
The claim is readable.
The manifest is the first object.
It is not anonymous.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_alh_manifest import (
    ObservationError,
    check_alh_manifest,
)

_TABLE = "live_alh_manifest"
_KIND = "alh_manifest"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "anonymous",
    "anonymous_blob",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_alh_manifest (
    kind TEXT NOT NULL,
    bundle_id TEXT NOT NULL,
    first_object INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, bundle_id)
)
"""

_INSERT = """
INSERT INTO live_alh_manifest (
    kind, bundle_id, first_object, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, bundle_id, first_object, readable
FROM live_alh_manifest
WHERE kind = ? AND bundle_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_alh_manifest table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_alh_manifest_no_update",
        """
        CREATE TRIGGER live_alh_manifest_no_update
        BEFORE UPDATE ON live_alh_manifest
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_alh_manifest_no_delete",
        """
        CREATE TRIGGER live_alh_manifest_no_delete
        BEFORE DELETE ON live_alh_manifest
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


def _bundle(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _manifest_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    bundle_id = _bundle(accepted.get("bundle_id"))
    _true_bit(accepted, "first_object")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        bundle_id,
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


def store_alh_manifest(
    conn: sqlite3.Connection,
    *,
    bundle_id: object,
    bundle_version: object,
    creator_key_id: object,
    artifact_class: object,
    affordance_class: object,
    input_subscription: object,
    budget_request: object,
    fallback_mode: object,
    portable_logic_hash: object,
    backend_artifact_hash: object,
    created_at: object,
    signature_present: object = True,
    anonymous_blob: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one manifest. The same bundle does not write again."""
    accepted = check_alh_manifest(
        bundle_id=bundle_id,
        bundle_version=bundle_version,
        creator_key_id=creator_key_id,
        artifact_class=artifact_class,
        affordance_class=affordance_class,
        input_subscription=input_subscription,
        budget_request=budget_request,
        fallback_mode=fallback_mode,
        portable_logic_hash=portable_logic_hash,
        backend_artifact_hash=backend_artifact_hash,
        created_at=created_at,
        signature_present=signature_present,
        anonymous_blob=anonymous_blob,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _manifest_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
