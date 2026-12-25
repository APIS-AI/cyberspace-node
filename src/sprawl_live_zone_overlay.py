"""Store one live zone overlay after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An overlay is written only after check_zone_overlay accepts it.
This module does not copy those rules.
The row records the kind, the zone, and that the row is readable.
The check returns the zone, so that stays on the row.
A zone is a plugin overlay.
The plugin bit stays off the row.
It is not core law.
Core law stays off the row.
Core mechanics do not depend on a zone.
Core dependence stays off the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the zone.
The same zone does not write again.
A true plugin overlay does not write again.
A false flag does not change the row.
Those bits are not the row.
A zone id of only spaces is stored as given.
An empty zone is not a row.
A different zone is another row.
A different readable bit for that zone is history_rewrite and leaves the row.
A kind that is not zone overlay returns without a write.
A zone that is missing, not a string, or empty is history_rewrite.
A string subclass is not a string.
A readable bit that is false is history_rewrite.
A readable bit that is missing or not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing or not a bool returns without a write.
A result that names a plugin overlay, core law, core dependence, a balance,
or a SOL hold is history_rewrite when that value is not false.
A missing core law still records the row.
A missing plugin overlay still records the row.
A bad zone, a claim that is not an overlay, core law, core dependence, and a
dishonest flag stay off the row.
A hold of SOL, a written balance, and a routed balance stay off the row.
The check refuses them and does not return them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not make a zone core law.
It does not store the plugin bit.
It does not store core law.
It does not store core dependence.
It does not store a private key.
The claim is readable.
A zone is a plugin overlay.
It is not core law.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_zone_overlay import (
    ObservationError,
    check_zone_overlay,
)

_TABLE = "live_zone_overlay"
_KIND = "zone_overlay"
_QUIET = (
    "stored",
    "readable",
)
_CLOSED = (
    "plugin_overlay",
    "core_law",
    "core_depends",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_zone_overlay (
    kind TEXT NOT NULL,
    zone_id TEXT NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, zone_id)
)
"""

_INSERT = """
INSERT INTO live_zone_overlay (
    kind, zone_id, readable
) VALUES (?, ?, ?)
"""

_READ = """
SELECT kind, zone_id, readable
FROM live_zone_overlay
WHERE kind = ? AND zone_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_zone_overlay table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_zone_overlay_no_update",
        """
        CREATE TRIGGER live_zone_overlay_no_update
        BEFORE UPDATE ON live_zone_overlay
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_zone_overlay_no_delete",
        """
        CREATE TRIGGER live_zone_overlay_no_delete
        BEFORE DELETE ON live_zone_overlay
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


def _zone(value: object) -> str:
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _overlay_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = accepted.get("kind")
    if type(kind) is not str or kind != _KIND:
        raise ObservationError("history_rewrite")
    zone_id = _zone(accepted.get("zone_id"))
    readable = _bool_bit(accepted, "readable")
    if readable is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        zone_id,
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


def store_zone_overlay(
    conn: sqlite3.Connection,
    *,
    zone_id: object,
    plugin_overlay: object = False,
    core_law: object = False,
    core_depends: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one overlay. The same zone does not write again."""
    accepted = check_zone_overlay(
        zone_id=zone_id,
        plugin_overlay=plugin_overlay,
        core_law=core_law,
        core_depends=core_depends,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if accepted.get("kind") != _KIND or not _quiet(accepted):
        return accepted
    if accepted["stored"] is not False or accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _overlay_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
