"""Store one live plugin succession after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A succession is written only after check_plugin_succession accepts it.
This module does not copy those rules.
The check returns kind plugin_succession, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin code share row.
A missing kind still records the row.
A plain kind of plugin_succession is the same row.
A kind that is not plugin succession returns without a write.
A kind that is a string subclass of plugin_succession is history_rewrite.
A kind that is a string subclass of another word returns without a write.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool returns without a write.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
Section 19 is one public act on a surface that is not a backend function.
The backend names are ads, listings, markets, contracts, identity, and logins.
A near name is not one of those names.
change is upgrade, replace, or none.
An upgrade keeps the plugin id and changes the version.
The returned next_plugin_id is that same plugin id.
The returned version is the old version.
The returned next_version is the new version.
A replacement names a different plugin id.
The returned next_plugin_id is that other id.
The returned next_version is None.
A version on the input may be present, and the returned version is that
string, or None when the input names none.
A next_version on a replacement is id_is_the_change.
A reading with change none leaves the plugin where it is.
The returned next_plugin_id, version, and next_version are None.
by_public is false.
improves_with_technology may be true or false on a none reading.
A surface that does not improve is not upgraded and is not replaced.
improves false on upgrade or replace is does_not_improve.
The public does an upgrade or a replacement.
by_public false on those acts is public_does_it.
The new plugin does not take the old private store.
old_store_kept is true.
id_kept is true on none and on upgrade, and false on replace.
place is plugin.
public_may_upgrade and public_may_replace equal improves_with_technology.
The check does not install and does not join.
The row records surface, plugin_id, change, next_plugin_id, version,
next_version, improves_with_technology, by_public, public_may_upgrade,
public_may_replace, id_kept, old_store_kept, and place, plus the accepted
bit and that the row is readable.
A None from the check is an empty string on the row for next_plugin_id,
version, and next_version.
Empty is not a second value.
The bools are integers.
place is plugin on every row.
Uniqueness is surface, plugin_id, change, next_plugin_id, version, and
next_version.
The same six do not write again.
none, upgrade, and replace are different rows.
A different version pair is another upgrade row.
A different successor is another replace row.
A different recorded version on a replacement is another row.
improves_with_technology, by_public, public_may_upgrade,
public_may_replace, id_kept, old_store_kept, and place stay on the row
and are not the key.
A different one of those for the same six is history_rewrite and leaves
the row.
A missing place still records as plugin.
A place that is not plugin is history_rewrite.
A returned place that is a string subclass is history_rewrite.
On none, a missing next_plugin_id, version, or next_version records as
empty.
A string in one of those three is history_rewrite.
On an upgrade, a missing next_plugin_id records as the plugin id.
A different id is history_rewrite.
A missing version or next_version is history_rewrite.
The two versions are plain strings and they differ.
On a replacement, a missing next_plugin_id is history_rewrite.
An empty next_plugin_id, or one equal to the plugin id, is history_rewrite.
A missing next_version records as empty.
A string next_version is history_rewrite.
A missing version records as empty.
A plain version string stays on the row and is part of the key.
id_kept missing records as true on none and on upgrade, and as false on
replace.
A value that is not that bit is history_rewrite.
old_store_kept missing records as true.
A value that is not true is history_rewrite.
On an upgrade or a replacement, a missing improves_with_technology records
as true, and false is history_rewrite.
On none, improves_with_technology is not fixed.
A missing one is history_rewrite.
by_public missing records as false on none and as true on an upgrade or a
replacement.
public_may_upgrade and public_may_replace missing record as
improves_with_technology.
One that is not that bool, or not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
An empty surface, or a surface whose type is not str, is name_missing.
That is checked first.
An empty plugin id, or a plugin id whose type is not str, is id_missing.
A backend surface is backend_stays.
A change that is not a plain string, or is not upgrade, replace, or none,
is bad_change.
Those refusals write nothing.
The store does not add a stricter input rule.
A returned surface, plugin id, or change that is missing, not a plain
string, or not an accepted change is history_rewrite.
A returned next plugin id, version, or next version that is a string
subclass is history_rewrite.
copies_private_store, touches_backend, becomes_base, installs, joins,
holds_sol, writes_balance, routes_sol, and stored stay off the row.
The check returns each of those false on an accepted reading.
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

from sprawl_plugin_succession import (
    ObservationError,
    check_plugin_succession,
)

_TABLE = "live_plugin_succession"
_KIND = "plugin_succession"
_CHANGES = frozenset({"upgrade", "replace", "none"})
_OFF = (
    "copies_private_store",
    "touches_backend",
    "becomes_base",
    "installs",
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_succession (
    kind TEXT NOT NULL,
    surface TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    change TEXT NOT NULL,
    next_plugin_id TEXT NOT NULL,
    version TEXT NOT NULL,
    next_version TEXT NOT NULL,
    improves_with_technology INTEGER NOT NULL,
    by_public INTEGER NOT NULL,
    public_may_upgrade INTEGER NOT NULL,
    public_may_replace INTEGER NOT NULL,
    id_kept INTEGER NOT NULL,
    old_store_kept INTEGER NOT NULL,
    place TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        surface,
        plugin_id,
        change,
        next_plugin_id,
        version,
        next_version
    )
)
"""

_INSERT = """
INSERT INTO live_plugin_succession (
    kind,
    surface,
    plugin_id,
    change,
    next_plugin_id,
    version,
    next_version,
    improves_with_technology,
    by_public,
    public_may_upgrade,
    public_may_replace,
    id_kept,
    old_store_kept,
    place,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    surface,
    plugin_id,
    change,
    next_plugin_id,
    version,
    next_version,
    improves_with_technology,
    by_public,
    public_may_upgrade,
    public_may_replace,
    id_kept,
    old_store_kept,
    place,
    accepted,
    readable
FROM live_plugin_succession
WHERE surface = ?
  AND plugin_id = ?
  AND change = ?
  AND next_plugin_id = ?
  AND version = ?
  AND next_version = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_succession table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_succession_no_update",
        """
        CREATE TRIGGER live_plugin_succession_no_update
        BEFORE UPDATE ON live_plugin_succession
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_succession_no_delete",
        """
        CREATE TRIGGER live_plugin_succession_no_delete
        BEFORE DELETE ON live_plugin_succession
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


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _change(accepted: dict[str, object]) -> str:
    if "change" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["change"]
    if type(value) is not str or value not in _CHANGES:
        raise ObservationError("history_rewrite")
    return value


def _returned_text(accepted: dict[str, object], field: str) -> str | None:
    if field not in accepted or accepted[field] is None:
        return None
    value = accepted[field]
    if type(value) is not str:
        raise ObservationError("history_rewrite")
    return value


def _texts(
    accepted: dict[str, object],
    change: str,
    plugin_id: str,
) -> tuple[str, str, str]:
    nxt = _returned_text(accepted, "next_plugin_id")
    version = _returned_text(accepted, "version")
    nxt_version = _returned_text(accepted, "next_version")
    if change == "none":
        if nxt is not None or version is not None or nxt_version is not None:
            raise ObservationError("history_rewrite")
        return "", "", ""
    if change == "upgrade":
        if nxt is None:
            nxt = plugin_id
        elif nxt != plugin_id:
            raise ObservationError("history_rewrite")
        if version is None or nxt_version is None or version == nxt_version:
            raise ObservationError("history_rewrite")
        return nxt, version, nxt_version
    if nxt is None or nxt == "" or nxt == plugin_id:
        raise ObservationError("history_rewrite")
    if nxt_version is not None:
        raise ObservationError("history_rewrite")
    if version is None:
        version = ""
    return nxt, version, ""


def _bit(accepted: dict[str, object], field: str, required: bool) -> int:
    if field not in accepted:
        return 1 if required else 0
    value = accepted[field]
    if type(value) is not bool or value is not required:
        raise ObservationError("history_rewrite")
    return 1 if required else 0


def _improves(accepted: dict[str, object], change: str) -> int:
    field = "improves_with_technology"
    if change == "none":
        if field not in accepted:
            raise ObservationError("history_rewrite")
        value = accepted[field]
        if type(value) is not bool:
            raise ObservationError("history_rewrite")
        return 1 if value else 0
    return _bit(accepted, field, True)


def _place(accepted: dict[str, object]) -> str:
    if "place" not in accepted:
        return "plugin"
    value = accepted["place"]
    if type(value) is not str or value != "plugin":
        raise ObservationError("history_rewrite")
    return value


def _succession_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    surface = _plain(accepted, "surface")
    plugin_id = _plain(accepted, "plugin_id")
    change = _change(accepted)
    nxt, version, nxt_version = _texts(accepted, change, plugin_id)
    improves = _improves(accepted, change)
    by_public = _bit(accepted, "by_public", change != "none")
    may_upgrade = _bit(accepted, "public_may_upgrade", improves == 1)
    may_replace = _bit(accepted, "public_may_replace", improves == 1)
    id_kept = _bit(accepted, "id_kept", change != "replace")
    old_store = _bit(accepted, "old_store_kept", True)
    place = _place(accepted)
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    return (
        kind,
        surface,
        plugin_id,
        change,
        nxt,
        version,
        nxt_version,
        improves,
        by_public,
        may_upgrade,
        may_replace,
        id_kept,
        old_store,
        place,
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_succession(
    conn: sqlite3.Connection,
    *,
    surface: object,
    plugin_id: object,
    change: object,
    improves_with_technology: object,
    by_public: object,
    next_plugin_id: object = None,
    version: object = None,
    next_version: object = None,
    copies_private_store: object = False,
    touches_backend: object = False,
    becomes_base: object = False,
    installs: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted act. The same six do not write again."""
    accepted = check_plugin_succession(
        surface=surface,
        plugin_id=plugin_id,
        change=change,
        improves_with_technology=improves_with_technology,
        by_public=by_public,
        next_plugin_id=next_plugin_id,
        version=version,
        next_version=next_version,
        copies_private_store=copies_private_store,
        touches_backend=touches_backend,
        becomes_base=becomes_base,
        installs=installs,
        joins=joins,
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
    key = _succession_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
