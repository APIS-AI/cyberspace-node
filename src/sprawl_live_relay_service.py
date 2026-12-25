"""Store one live relay service after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A relay service is written only after check_relay_service accepts it.
This module does not copy those rules.
The row records the relay id, the qualification mode, whether the relay
is qualified, and whether the listing is public.
Official and community are a public listing.
Private and delisted are not.
The public key, the name, the key id, the status, the region, the version,
the health url, the contact, and the timestamps stay off the row.
The same relay id and qualification mode do not write again.
A different relay id keeps its own row.
A different qualification mode keeps its own row.
A different qualified bit, listing bit, or readable bit on that row
is history_rewrite and leaves the row.
A mode outside official, community, private, and delisted is history_rewrite
and leaves the row.
A qualified bit that does not match the mode is history_rewrite.
A listing bit that does not match the mode is history_rewrite.
A missing field, a bad qualification, a social identity, an issued identity,
a stored key, and a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, balance, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not register a relay.
It does not print a key.
"""

from __future__ import annotations

import sqlite3

from sprawl_relay_service import ObservationError, check_relay_service

_TABLE = "live_relay_service"
_MODES = frozenset({"official", "community", "private", "delisted"})
_PUBLIC = frozenset({"official", "community"})
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stores_key",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_relay_service (
    relay_id TEXT NOT NULL,
    qualification_mode TEXT NOT NULL,
    qualified INTEGER NOT NULL,
    public_listing INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (relay_id, qualification_mode)
)
"""

_INSERT = """
INSERT INTO live_relay_service (
    relay_id, qualification_mode, qualified, public_listing, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT relay_id, qualification_mode, qualified, public_listing, readable
FROM live_relay_service
WHERE relay_id = ? AND qualification_mode = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_relay_service table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_relay_service_no_update",
        """
        CREATE TRIGGER live_relay_service_no_update
        BEFORE UPDATE ON live_relay_service
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_relay_service_no_delete",
        """
        CREATE TRIGGER live_relay_service_no_delete
        BEFORE DELETE ON live_relay_service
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


def _service_key(accepted: dict[str, object]) -> tuple[object, ...]:
    relay_id = _text(accepted, "relay_id")
    mode = _text(accepted, "qualification_mode")
    if mode not in _MODES:
        raise ObservationError("history_rewrite")
    qualified = _bool_bit(accepted, "qualified")
    listing = _bool_bit(accepted, "public_listing")
    readable = _bool_bit(accepted, "readable")
    public = mode in _PUBLIC
    if qualified is not public:
        raise ObservationError("history_rewrite")
    if listing is not public:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    bit = 1 if public else 0
    return (relay_id, mode, bit, bit, 1)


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


def store_relay_service(
    conn: sqlite3.Connection,
    *,
    relay_id: object,
    relay_name: object,
    relay_key_id: object,
    public_key: object,
    status: object,
    geographic_region: object,
    software_version: object,
    health_url: object,
    operator_contact: object,
    created_at: object,
    updated_at: object,
    qualification_mode: object,
    requires_social_identity: object = False,
    service_identity_is_social: object = False,
    issues_identity: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
    stores_key: object = False,
) -> dict[str, object]:
    """Store one relay service. The same relay and mode do not write again."""
    accepted = check_relay_service(
        relay_id=relay_id,
        relay_name=relay_name,
        relay_key_id=relay_key_id,
        public_key=public_key,
        status=status,
        geographic_region=geographic_region,
        software_version=software_version,
        health_url=health_url,
        operator_contact=operator_contact,
        created_at=created_at,
        updated_at=updated_at,
        qualification_mode=qualification_mode,
        requires_social_identity=requires_social_identity,
        service_identity_is_social=service_identity_is_social,
        issues_identity=issues_identity,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
        stores_key=stores_key,
    )
    if accepted.get("kind") != "relay_service" or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _service_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
