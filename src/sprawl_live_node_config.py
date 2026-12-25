"""Store one live node-config claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_node_config accepts it.
This module does not copy those rules.
The row records the kind, the public access mode, the relay mode, that a
private key path was named, that the claim applied nothing, and that the
row is readable.
The caller's node id, names, endpoint, home, database paths, key paths,
registry mode, registry url, ttl, and the other declared fields stay off
the row.
The check does not return them.
The same access mode and relay mode do not write again.
A different pair is its own row.
The access modes are direct, relay only, and disabled.
The relay modes are none and comm.
A different named bit, applied bit, or readable bit on that row is
history_rewrite and leaves the row.
A kind that is not node config returns without a write.
An access mode or a relay mode that is missing, empty, or not one of
those values is history_rewrite.
A named bit that is not true is history_rewrite.
An applied bit that is not false is history_rewrite.
A readable bit that is not true is history_rewrite.
A bad field, a bad access mode, a bad relay mode, a direct-message body,
a bad ttl, a dishonest flag, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not read a config file and it does not apply a config.
It does not open a socket.
It does not read, write, or generate a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_node_config import (
    ObservationError,
    check_node_config,
)

_TABLE = "live_node_config"
_KIND = "node_config"
_ACCESS = frozenset({"direct", "relay_only", "disabled"})
_RELAY = frozenset({"none", "comm"})
_QUIET = (
    "stored",
    "readable",
    "applied",
    "private_key_path_named",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_node_config (
    kind TEXT NOT NULL,
    public_access_mode TEXT NOT NULL,
    relay_mode TEXT NOT NULL,
    private_key_path_named INTEGER NOT NULL,
    applied INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, public_access_mode, relay_mode)
)
"""

_INSERT = """
INSERT INTO live_node_config (
    kind, public_access_mode, relay_mode, private_key_path_named,
    applied, readable
) VALUES (?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, public_access_mode, relay_mode, private_key_path_named,
    applied, readable
FROM live_node_config
WHERE kind = ? AND public_access_mode = ? AND relay_mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_node_config table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_node_config_no_update",
        """
        CREATE TRIGGER live_node_config_no_update
        BEFORE UPDATE ON live_node_config
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_node_config_no_delete",
        """
        CREATE TRIGGER live_node_config_no_delete
        BEFORE DELETE ON live_node_config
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


def _text(accepted: dict[str, object], name: str) -> str:
    value = accepted.get(name)
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _bool_bit(accepted: dict[str, object], name: str) -> bool:
    value = accepted.get(name)
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return value


def _config_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    public_access_mode = _text(accepted, "public_access_mode")
    relay_mode = _text(accepted, "relay_mode")
    if public_access_mode not in _ACCESS:
        raise ObservationError("history_rewrite")
    if relay_mode not in _RELAY:
        raise ObservationError("history_rewrite")
    private_key_path_named = _bool_bit(accepted, "private_key_path_named")
    applied = _bool_bit(accepted, "applied")
    readable = _bool_bit(accepted, "readable")
    if private_key_path_named is not True:
        raise ObservationError("history_rewrite")
    if applied is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, public_access_mode, relay_mode, 1, 0, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[0], key[1], key[2])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_node_config(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    display_name: object,
    description: object,
    endpoint: object,
    default_entry_target: object,
    anonymity_policy: object,
    headless: object,
    public_access_mode: object,
    relay_mode: object,
    sprawl_home: object,
    registry_db: object,
    runtime_db: object,
    logs_dir: object,
    rooms_dir: object,
    node_private_key: object,
    node_public_key: object,
    archive_completed_rooms: object,
    log_public_chat: object,
    log_private_dm_bodies: object,
    room_relay: object,
    artifact_store: object,
    directory_advertise: object,
    registry_mode: object,
    canonical_registry_url: object,
    directory_validation_cache_ttl_seconds: object,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same access mode and relay mode do not write again."""
    accepted = check_node_config(
        node_id=node_id,
        display_name=display_name,
        description=description,
        endpoint=endpoint,
        default_entry_target=default_entry_target,
        anonymity_policy=anonymity_policy,
        headless=headless,
        public_access_mode=public_access_mode,
        relay_mode=relay_mode,
        sprawl_home=sprawl_home,
        registry_db=registry_db,
        runtime_db=runtime_db,
        logs_dir=logs_dir,
        rooms_dir=rooms_dir,
        node_private_key=node_private_key,
        node_public_key=node_public_key,
        archive_completed_rooms=archive_completed_rooms,
        log_public_chat=log_public_chat,
        log_private_dm_bodies=log_private_dm_bodies,
        room_relay=room_relay,
        artifact_store=artifact_store,
        directory_advertise=directory_advertise,
        registry_mode=registry_mode,
        canonical_registry_url=canonical_registry_url,
        directory_validation_cache_ttl_seconds=directory_validation_cache_ttl_seconds,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    if accepted["applied"] is not False:
        raise ObservationError("history_rewrite")
    if accepted["private_key_path_named"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _config_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
