"""Store one live plugin surface after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A surface is written only after check_plugin_surface accepts it.
This module does not copy those rules.
The check returns kind plugin_surface, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin code share row.
A missing kind still records the row.
A plain kind of plugin_surface is the same row.
A kind that is not plugin surface returns without a write.
A kind that is a string subclass of plugin_surface is history_rewrite.
A kind that is a string subclass of another word returns without a write.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool returns without a write.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
Section 18 names what stays in the base.
The backend names are ads, listings, markets, contracts, identity, and logins.
Those six do not improve, the public does not replace them, a plugin does
not touch them, and they stay in the base.
place is base.
Any other plain name is a plugin.
A plugin touches it and does not stay in the base.
place is plugin.
improves_with_technology and public_may_replace are the same bool.
Both true is a surface that can get better.
Both false is a surface that cannot.
A near name is not a backend name.
The check does not install and does not move a function.
The row records name, place, improves_with_technology, public_may_replace,
plugin_touches, and stays_in_base, plus the accepted bit and that the row
is readable.
The four bools are integers.
Uniqueness is the name.
The same name does not write again.
place and the four bools stay on the row and are not the key.
A different one of those for the same name is history_rewrite and leaves
the row.
A missing place still records as base for a backend name and plugin for
any other name.
A place that is not that word is history_rewrite.
A returned place that is a string subclass is history_rewrite.
On a backend name, a missing improves_with_technology, public_may_replace,
or plugin_touches records as false, and a missing stays_in_base records
as true.
On a plugin name, a missing plugin_touches records as true, and a missing
stays_in_base records as false.
A missing improves_with_technology records as public_may_replace, and a
missing public_may_replace records as improves_with_technology.
Both missing is history_rewrite, because that name does not require true
or false.
One that is not the required value, or not a bool, is history_rewrite.
The check uses type is str for the name.
A string subclass is not a string.
An empty name, or a name whose type is not str, is name_missing.
That writes nothing.
The store does not add a stricter input rule.
A returned name that is missing, not a plain string, or empty is
history_rewrite.
joins, installs, holds_sol, writes_balance, routes_sol, and stored stay
off the row.
The check returns each of those false.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A stored bit that is not a bool returns without a write before that rule.
A result that names a balance, an internal economy, plugin object
semantics, or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not install, does not move a function, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_surface import (
    ObservationError,
    check_plugin_surface,
)

_TABLE = "live_plugin_surface"
_KIND = "plugin_surface"
_BACKEND = frozenset(
    {
        "ads",
        "listings",
        "markets",
        "contracts",
        "identity",
        "logins",
    }
)
_OFF = (
    "joins",
    "installs",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_surface (
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    place TEXT NOT NULL,
    improves_with_technology INTEGER NOT NULL,
    public_may_replace INTEGER NOT NULL,
    plugin_touches INTEGER NOT NULL,
    stays_in_base INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (name)
)
"""

_INSERT = """
INSERT INTO live_plugin_surface (
    kind,
    name,
    place,
    improves_with_technology,
    public_may_replace,
    plugin_touches,
    stays_in_base,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    name,
    place,
    improves_with_technology,
    public_may_replace,
    plugin_touches,
    stays_in_base,
    accepted,
    readable
FROM live_plugin_surface
WHERE name = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_surface table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_surface_no_update",
        """
        CREATE TRIGGER live_plugin_surface_no_update
        BEFORE UPDATE ON live_plugin_surface
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_surface_no_delete",
        """
        CREATE TRIGGER live_plugin_surface_no_delete
        BEFORE DELETE ON live_plugin_surface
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


def _no_balance(accepted: dict[str, object]) -> None:
    for name in _OFF:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _name(accepted: dict[str, object]) -> str:
    if "name" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["name"]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _place(accepted: dict[str, object], name: str) -> str:
    required = "base" if name in _BACKEND else "plugin"
    if "place" not in accepted:
        return required
    value = accepted["place"]
    if type(value) is not str or value != required:
        raise ObservationError("history_rewrite")
    return value


def _required_bit(
    accepted: dict[str, object],
    field: str,
    required: bool,
) -> int:
    if field not in accepted:
        return 1 if required else 0
    value = accepted[field]
    if type(value) is not bool or value is not required:
        raise ObservationError("history_rewrite")
    return 1 if required else 0


def _plugin_pair(accepted: dict[str, object]) -> tuple[int, int]:
    improves_name = "improves_with_technology"
    replace_name = "public_may_replace"
    has_improves = improves_name in accepted
    has_replace = replace_name in accepted
    if not has_improves and not has_replace:
        raise ObservationError("history_rewrite")
    if has_improves and has_replace:
        improves = accepted[improves_name]
        replace = accepted[replace_name]
        if (
            type(improves) is not bool
            or type(replace) is not bool
            or improves is not replace
        ):
            raise ObservationError("history_rewrite")
        bit = 1 if improves else 0
        return bit, bit
    present = accepted[improves_name if has_improves else replace_name]
    if type(present) is not bool:
        raise ObservationError("history_rewrite")
    bit = 1 if present else 0
    return bit, bit


def _bools(accepted: dict[str, object], name: str) -> tuple[int, int, int, int]:
    if name in _BACKEND:
        return (
            _required_bit(accepted, "improves_with_technology", False),
            _required_bit(accepted, "public_may_replace", False),
            _required_bit(accepted, "plugin_touches", False),
            _required_bit(accepted, "stays_in_base", True),
        )
    touches = _required_bit(accepted, "plugin_touches", True)
    stays = _required_bit(accepted, "stays_in_base", False)
    improves, replace = _plugin_pair(accepted)
    return improves, replace, touches, stays


def _surface_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    name = _name(accepted)
    place = _place(accepted, name)
    improves, replace, touches, stays = _bools(accepted, name)
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    return (kind, name, place, improves, replace, touches, stays, 1, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_surface(
    conn: sqlite3.Connection,
    *,
    name: object,
    improves_with_technology: object,
    public_may_replace: object,
    plugin_touches: object,
    stays_in_base: object,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted surface. The same name does not write again."""
    accepted = check_plugin_surface(
        name=name,
        improves_with_technology=improves_with_technology,
        public_may_replace=public_may_replace,
        plugin_touches=plugin_touches,
        stays_in_base=stays_in_base,
        joins=joins,
        installs=installs,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for field in ("stored", "readable"):
        if field in accepted and type(accepted[field]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _surface_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
