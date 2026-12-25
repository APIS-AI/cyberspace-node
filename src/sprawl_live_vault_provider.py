"""Store one live vault provider after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A provider is written only after check_vault_provider accepts it.
This module does not copy those rules.
The row records the kind, the provider, whether custody is explicit, that
hosting is not ownership, and that the row is readable.
The check returns the provider, the custody bit, and the owner bit, so those
stay on the row.
The owner bit is false. Hosting is not ownership.
The custody bit is the check's explicit custody bit.
Hosting bytes stays off the row.
Becoming the owner, a transfer without authority, a silent erase, and a remint
stay off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the provider and the custody bit.
The same provider and custody bit do not write again.
A false flag does not change the row.
Hosting bytes and not hosting bytes of the same provider and custody bit do
not write again.
A whitespace provider is its own row.
A different provider is another row.
A different custody bit is another row.
A different owner bit for that provider and custody bit is history_rewrite
and leaves the row.
A different readable bit for that provider and custody bit is history_rewrite
and leaves the row.
A kind that is not vault provider returns without a write.
A provider that is missing, not a string, or empty is history_rewrite.
A custody bit that is missing or not a bool is history_rewrite.
An owner bit that is missing, not a bool, or not false is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names hosting bytes, becoming the owner, a transfer without
authority, a silent erase, a remint, or a SOL hold is history_rewrite.
A bad provider and a dishonest flag stay off the row.
Becoming the owner, a transfer without authority, a silent erase, a remint, a
SOL hold, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not make the host the owner.
It does not transfer without authority.
It does not erase history.
It does not remint.
It does not store whether the provider hosts bytes.
It does not read, write, or generate a private key.
The claim is readable.
The owner bit stays false.
Hosting is not ownership.
The custody bit is explicit or not.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_vault_provider import (
    ObservationError,
    check_vault_provider,
)

_TABLE = "live_vault_provider"
_KIND = "vault_provider"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "hosts_payload",
    "becomes_owner",
    "transfers_without_authority",
    "erases_history",
    "remints",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_vault_provider (
    kind TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    explicit_custody INTEGER NOT NULL,
    owner INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, provider_id, explicit_custody)
)
"""

_INSERT = """
INSERT INTO live_vault_provider (
    kind, provider_id, explicit_custody, owner, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, provider_id, explicit_custody, owner, readable
FROM live_vault_provider
WHERE kind = ? AND provider_id = ? AND explicit_custody = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_vault_provider table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_vault_provider_no_update",
        """
        CREATE TRIGGER live_vault_provider_no_update
        BEFORE UPDATE ON live_vault_provider
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_vault_provider_no_delete",
        """
        CREATE TRIGGER live_vault_provider_no_delete
        BEFORE DELETE ON live_vault_provider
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


def _provider_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    provider_id = accepted.get("provider_id")
    if type(provider_id) is not str or provider_id == "":
        raise ObservationError("history_rewrite")
    explicit_custody = _bool_bit(accepted, "explicit_custody")
    owner = _bool_bit(accepted, "owner")
    if owner is not False:
        raise ObservationError("history_rewrite")
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        provider_id,
        1 if explicit_custody else 0,
        0,
        1,
    )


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


def store_vault_provider(
    conn: sqlite3.Connection,
    *,
    provider_id: object,
    hosts_payload: object = True,
    explicit_custody: object = False,
    becomes_owner: object = False,
    transfers_without_authority: object = False,
    erases_history: object = False,
    remints: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one provider. The same provider and custody bit do not write again."""
    accepted = check_vault_provider(
        provider_id=provider_id,
        hosts_payload=hosts_payload,
        explicit_custody=explicit_custody,
        becomes_owner=becomes_owner,
        transfers_without_authority=transfers_without_authority,
        erases_history=erases_history,
        remints=remints,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _provider_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
