"""Store one live plugin promotion after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin promotion is written only after check_plugin_promotion accepts it.
This module does not copy those rules.
The check returns kind plugin_promotion, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin allowance row.
A missing kind still records the row.
A plain kind of plugin_promotion is the same row.
A kind that is not that plain string is history_rewrite.
A kind that is a string subclass of plugin_promotion is history_rewrite.
A kind that is a string subclass of another word is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool is history_rewrite.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
The check has no node id and no user id.
This store does not add either one.
Section 5 is the kernel promotion workflow.
One reading names one plugin, one need, and one primitive.
The needs are persistence, enforcement, and transport.
A primitive that is already a surface is not this reading.
Those surfaces are room, object, channel, position, manifest,
permission, and client_view.
A primitive named plugin, just_a_plugin, or just a plugin is a disguise.
A generally useful primitive is a generic surface that plugins may use.
One that is not generally useful is not a generic surface and plugins
may not use it.
described is true on every row.
disguise and hardcoded are false on every row.
The check does not promote the primitive.
Naming it stays in sprawl_plugin_decision.py.
This store does not call that module.
The row records kind, plugin_id, need, primitive, described,
generally_useful, generic_surface, plugins_may_use, disguise, and
hardcoded, plus the accepted bit and that the row is readable.
The bools are integers.
generic_surface and plugins_may_use match generally_useful on every row.
Uniqueness is plugin_id, need, and primitive.
The same triple does not write again.
Another need, another primitive, or another plugin id is another row.
None of them is NULL.
The bools stay on the row and are not the key.
A different bool for the same triple is history_rewrite and leaves the row.
A missing plugin id is history_rewrite.
A plugin id that is not a plain non-empty string is history_rewrite.
A returned plugin id that is a string subclass is history_rewrite.
A missing need is history_rewrite.
A need that is not the plain string persistence, enforcement, or
transport is history_rewrite.
A returned need that is a string subclass is history_rewrite.
A missing primitive is history_rewrite.
An empty primitive, or a primitive whose type is not str, is
history_rewrite.
A returned primitive that is one of the seven surfaces is history_rewrite.
A returned primitive that is plugin, just_a_plugin, or just a plugin is
history_rewrite.
generally_useful missing is history_rewrite.
It is the bool the check returned, stored as 0 or 1.
A value that is not a bool is history_rewrite.
generic_surface or plugins_may_use missing records as that same bool.
A value that is not that bool is history_rewrite.
described missing records as true.
False, or a value that is not a bool, is history_rewrite.
disguise or hardcoded missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: disguise false, hardcoded false,
promotes false, joins false, installs false, holds_sol false,
writes_balance false, and routes_sol false.
promotes, joins, installs, holds_sol, writes_balance, routes_sol, and
stored stay off the row.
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
It does not promote, does not install, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_promotion import (
    ObservationError,
    check_plugin_promotion,
)

_TABLE = "live_plugin_promotion"
_KIND = "plugin_promotion"
_NEEDS = frozenset({"persistence", "enforcement", "transport"})
_SURFACES = frozenset(
    {
        "room",
        "object",
        "channel",
        "position",
        "manifest",
        "permission",
        "client_view",
    }
)
_DISGUISE = frozenset({"plugin", "just_a_plugin", "just a plugin"})
_OFF = (
    "promotes",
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
CREATE TABLE IF NOT EXISTS live_plugin_promotion (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    need TEXT NOT NULL,
    primitive TEXT NOT NULL,
    described INTEGER NOT NULL,
    generally_useful INTEGER NOT NULL,
    generic_surface INTEGER NOT NULL,
    plugins_may_use INTEGER NOT NULL,
    disguise INTEGER NOT NULL,
    hardcoded INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id, need, primitive)
)
"""

_INSERT = """
INSERT INTO live_plugin_promotion (
    kind,
    plugin_id,
    need,
    primitive,
    described,
    generally_useful,
    generic_surface,
    plugins_may_use,
    disguise,
    hardcoded,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    need,
    primitive,
    described,
    generally_useful,
    generic_surface,
    plugins_may_use,
    disguise,
    hardcoded,
    accepted,
    readable
FROM live_plugin_promotion
WHERE plugin_id = ? AND need = ? AND primitive = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_promotion table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_promotion_no_update",
        """
        CREATE TRIGGER live_plugin_promotion_no_update
        BEFORE UPDATE ON live_plugin_promotion
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_promotion_no_delete",
        """
        CREATE TRIGGER live_plugin_promotion_no_delete
        BEFORE DELETE ON live_plugin_promotion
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


def _plugin_id(accepted: dict[str, object]) -> str:
    if "plugin_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["plugin_id"]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _need(accepted: dict[str, object]) -> str:
    if "need" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["need"]
    if type(value) is not str or value not in _NEEDS:
        raise ObservationError("history_rewrite")
    return value


def _primitive(accepted: dict[str, object]) -> str:
    if "primitive" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["primitive"]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    if value in _SURFACES or value in _DISGUISE:
        raise ObservationError("history_rewrite")
    return value


def _kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _useful(accepted: dict[str, object]) -> int:
    if "generally_useful" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["generally_useful"]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _matched(accepted: dict[str, object], field: str, useful: int) -> int:
    required = useful == 1
    if field not in accepted:
        return 1 if required else 0
    value = accepted[field]
    if type(value) is not bool or value is not required:
        raise ObservationError("history_rewrite")
    return 1 if required else 0


def _true_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _accepted_bit(accepted: dict[str, object]) -> int:
    if "accepted" not in accepted:
        return 1
    value = accepted["accepted"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _readable(accepted: dict[str, object]) -> int:
    if "readable" not in accepted:
        return 1
    value = accepted["readable"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _promotion_key(accepted: dict[str, object]) -> tuple[object, ...]:
    useful = _useful(accepted)
    return (
        _kind(accepted),
        _plugin_id(accepted),
        _need(accepted),
        _primitive(accepted),
        _true_bit(accepted, "described"),
        useful,
        _matched(accepted, "generic_surface", useful),
        _matched(accepted, "plugins_may_use", useful),
        _false_bit(accepted, "disguise"),
        _false_bit(accepted, "hardcoded"),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[2], key[3])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_promotion(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    need: object,
    primitive: object,
    described: object,
    generally_useful: object,
    generic_surface: object,
    plugins_may_use: object,
    disguise: object = False,
    hardcoded: object = False,
    promotes: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same triple does not write again."""
    accepted = check_plugin_promotion(
        plugin_id=plugin_id,
        need=need,
        primitive=primitive,
        described=described,
        generally_useful=generally_useful,
        generic_surface=generic_surface,
        plugins_may_use=plugins_may_use,
        disguise=disguise,
        hardcoded=hardcoded,
        promotes=promotes,
        joins=joins,
        installs=installs,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _promotion_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
