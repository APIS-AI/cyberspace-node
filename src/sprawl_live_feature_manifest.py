"""Store one live feature-manifest claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_feature_manifest accepts it.
This module does not copy those rules.
The row records the kind, the channels the check delivers, that nothing
was installed, and that the row is readable.
The check returns the delivered channels and the installed bit, so those
stay on the row.
The permitted channels, the subscribed-channel input, the auto-install
flag, the subscribe-all flag, the unauthorized-surface flag, and the
explicit, additive, revocable, and minimal flags stay off the row.
Uniqueness is the delivered channel sequence.
The same sequence does not write again.
A wider permitted list with the same subscription is the same row.
A different order is another row.
An empty subscription is a row.
A different installed bit or readable bit for that sequence is
history_rewrite and leaves the row.
A kind that is not a feature manifest returns without a write.
A delivered sequence that is missing, not a tuple, or not nonempty
strings is history_rewrite.
An installed bit that is missing, not a bool, or not false is
history_rewrite.
A readable bit that is not true is history_rewrite.
A result that names a permitted list, a subscribed list, an auto install,
a subscribe-all, an unauthorized surface, or an explicit, additive,
revocable, or minimal flag is history_rewrite.
An auto install, a subscribe-all, an unauthorized surface, a subscription
outside the permitted list, a manifest that is not explicit, not additive,
not revocable, or not minimal, a bad channel list, a dishonest flag, and
a hold of SOL stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not install a feature and it does not subscribe a channel.
It does not store a private key.
It does not read, write, or generate a private key.
A manifest delivers only the channels it subscribed, and it installs
nothing.
"""

from __future__ import annotations

import sqlite3

from sprawl_feature_manifest import (
    ObservationError,
    check_feature_manifest,
)

_TABLE = "live_feature_manifest"
_KIND = "feature_manifest"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "permitted_channels",
    "subscribed_channels",
    "auto_install",
    "subscribe_all",
    "unauthorized_surface",
    "explicit",
    "additive",
    "revocable",
    "minimal",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_feature_manifest (
    kind TEXT NOT NULL,
    delivers TEXT NOT NULL,
    installed INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, delivers)
)
"""

_INSERT = """
INSERT INTO live_feature_manifest (
    kind, delivers, installed, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, delivers, installed, readable
FROM live_feature_manifest
WHERE kind = ? AND delivers = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_feature_manifest table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_feature_manifest_no_update",
        """
        CREATE TRIGGER live_feature_manifest_no_update
        BEFORE UPDATE ON live_feature_manifest
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_feature_manifest_no_delete",
        """
        CREATE TRIGGER live_feature_manifest_no_delete
        BEFORE DELETE ON live_feature_manifest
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


def _encode(channels: object) -> str:
    """Keep each name in order.

    A length prefix stops one name from absorbing the next, including a
    name that contains a colon. An empty delivery is an empty text.
    """
    if type(channels) is not tuple:
        raise ObservationError("history_rewrite")
    parts: list[str] = []
    for name in channels:
        if type(name) is not str or name == "":
            raise ObservationError("history_rewrite")
        parts.append(f"{len(name)}:{name}")
    return "".join(parts)


def _manifest_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    delivers = _encode(accepted.get("delivers"))
    installed = _bool_bit(accepted, "installed")
    readable = _bool_bit(accepted, "readable")
    if installed is not False:
        raise ObservationError("history_rewrite")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (kind, delivers, 0, 1)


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


def store_feature_manifest(
    conn: sqlite3.Connection,
    *,
    permitted_channels: object,
    subscribed_channels: object,
    auto_install: object = False,
    subscribe_all: object = False,
    unauthorized_surface: object = False,
    explicit: object = True,
    additive: object = True,
    revocable: object = True,
    minimal: object = True,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one claim. The same delivery does not write again."""
    accepted = check_feature_manifest(
        permitted_channels=permitted_channels,
        subscribed_channels=subscribed_channels,
        auto_install=auto_install,
        subscribe_all=subscribe_all,
        unauthorized_surface=unauthorized_surface,
        explicit=explicit,
        additive=additive,
        revocable=revocable,
        minimal=minimal,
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
