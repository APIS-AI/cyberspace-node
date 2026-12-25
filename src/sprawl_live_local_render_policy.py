"""Store one live local render policy after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A policy is written only after check_local_render_policy accepts it.
This module does not copy those rules.
The row records the kind, the client id, the protocol-enforced bit, and
that the row is readable.
The check returns the client id and the protocol-enforced bit, so those
stay on the row.
The protocol-enforced bit is false.
The protocol does not enforce the numbers.
A threshold stays off the row.
An allowlist stays off the row.
A creator list stays off the row.
A user-editable bit stays off the row.
A protocol-numbers bit stays off the row.
A ghost-always bit stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the client id.
The same client does not write again.
A different threshold does not write again.
A different allowlist does not write again.
A different creator list does not write again.
A false protocol-numbers bit does not change the row.
Those values are not the row.
A client id of only spaces is stored as given.
An empty client id is not a row.
A different client id is another row.
A case-different client id is another row.
A different protocol-enforced bit for that client is history_rewrite and
leaves the row.
A different readable bit for that client is history_rewrite and leaves the row.
A kind that is not a local render policy returns without a write.
A client id that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A protocol-enforced bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a threshold, an allowlist, a creator list, a
user-editable bit, a protocol-numbers bit, a ghost-always bit, a balance,
or a SOL hold is history_rewrite when that value is not false.
A missing threshold still records the row.
A missing allowlist still records the row.
A missing creator list still records the row.
A missing user-editable bit still records the row.
A missing protocol-numbers bit still records the row.
A missing ghost-always bit still records the row.
A bad client, a bad threshold, a bad allowlist, a bad creator, a locked
policy, no floor, protocol numbers, and a dishonest flag stay off the row.
A string subclass client id passes the check and is history_rewrite.
It is not a row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not apply a policy.
It does not render a shard.
It does not store a threshold.
It does not store an allowlist.
It does not store a creator.
It does not store a private key.
The claim is readable.
The protocol does not enforce the numbers.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_local_render_policy import (
    ObservationError,
    check_local_render_policy,
)

_TABLE = "live_local_render_policy"
_KIND = "local_render_policy"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "max_shard_inference_ms",
    "max_shard_vram_mb",
    "max_concurrent_shards",
    "max_total_vram_mb",
    "quantization_allowlist",
    "trusted_creators",
    "user_editable",
    "protocol_numbers",
    "ghost_always",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_local_render_policy (
    kind TEXT NOT NULL,
    client_id TEXT NOT NULL,
    protocol_enforced INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, client_id)
)
"""

_INSERT = """
INSERT INTO live_local_render_policy (
    kind, client_id, protocol_enforced, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, client_id, protocol_enforced, readable
FROM live_local_render_policy
WHERE kind = ? AND client_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_local_render_policy table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_local_render_policy_no_update",
        """
        CREATE TRIGGER live_local_render_policy_no_update
        BEFORE UPDATE ON live_local_render_policy
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_local_render_policy_no_delete",
        """
        CREATE TRIGGER live_local_render_policy_no_delete
        BEFORE DELETE ON live_local_render_policy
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


def _false_bit(accepted: dict[str, object], name: str) -> bool:
    value = _bool_bit(accepted, name)
    if value is not False:
        raise ObservationError("history_rewrite")
    return value


def _text(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _policy_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    client_id = _text(accepted.get("client_id"))
    _false_bit(accepted, "protocol_enforced")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        client_id,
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
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_local_render_policy(
    conn: sqlite3.Connection,
    *,
    client_id: object,
    max_shard_inference_ms: object,
    max_shard_vram_mb: object,
    max_concurrent_shards: object,
    max_total_vram_mb: object,
    quantization_allowlist: object,
    trusted_creators: object,
    user_editable: object = True,
    protocol_numbers: object = False,
    ghost_always: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one local render policy. The same client does not write again."""
    accepted = check_local_render_policy(
        client_id=client_id,
        max_shard_inference_ms=max_shard_inference_ms,
        max_shard_vram_mb=max_shard_vram_mb,
        max_concurrent_shards=max_concurrent_shards,
        max_total_vram_mb=max_total_vram_mb,
        quantization_allowlist=quantization_allowlist,
        trusted_creators=trusted_creators,
        user_editable=user_editable,
        protocol_numbers=protocol_numbers,
        ghost_always=ghost_always,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _policy_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
