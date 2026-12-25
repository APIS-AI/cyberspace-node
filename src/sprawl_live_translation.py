"""Store one live translation after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A translation is written only after check_translation accepts it.
This module does not copy those rules.
The check returns kind translation, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin code share row.
A missing kind still records the row.
A plain kind of translation is the same row.
A kind that is not translation returns without a write.
A kind that is a string subclass of translation is history_rewrite.
A kind that is a string subclass of another word returns without a write.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool returns without a write.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
Section 22 is translation of what people say.
The handler is plugin.
place is plugin.
scope is self or node.
self is a user asking for themselves.
for_self is true only on self, and covers_connected is false.
node is a node plugin offering the translation to the users connected
to that node.
covers_connected is true only on node, and for_self is false.
A small AI model may be that plugin.
The model does not have to be chosen, so small_ai_model may be true or false.
The surface can get better, so improves_with_technology is true and
public_may_replace is true.
It is not base code.
stays_in_base is false.
The original speech stays.
rewrites_speech is false.
The translation does not open speech the user cannot already read.
opens_unreadable is false.
It does not take ownership.
takes_ownership is false.
It does not run a model.
runs_model is false.
It does not emit a translation.
translates is false.
It does not translate between base models.
between_base_models is false.
It does not dictate movement.
dictates_movement is false.
The check does not install and does not join.
The row records node_id, user_id, scope, handler, place, for_self,
covers_connected, small_ai_model, improves_with_technology,
public_may_replace, stays_in_base, rewrites_speech, opens_unreadable,
takes_ownership, runs_model, translates, between_base_models, and
dictates_movement, plus the accepted bit and that the row is readable.
The bools are integers.
handler is plugin and place is plugin on every row.
Uniqueness is node_id, user_id, and scope.
The same three do not write again.
self and node are different rows.
Another user is another row.
Another node is another row.
small_ai_model stays on the row and is not the key.
A self reading that names a small model and a self reading that does not
are the same three, so only the first one is stored.
A different small_ai_model for the same three is history_rewrite and
leaves the row.
handler, place, and the other bools stay on the row and are not the key.
A different one of those for the same three is history_rewrite and leaves
the row.
A missing handler or place records as plugin.
A value that is not the plain string plugin is history_rewrite.
A returned handler or place that is a string subclass is history_rewrite.
A missing scope is history_rewrite.
A scope that is not the plain string self or node is history_rewrite.
A returned scope that is a string subclass is history_rewrite.
for_self missing records as true on self and as false on node.
covers_connected missing records as false on self and as true on node.
A value that is not that bool, or not a bool, is history_rewrite.
small_ai_model is not fixed.
A missing one is history_rewrite.
A value that is not a bool is history_rewrite.
improves_with_technology or public_may_replace missing records as true.
False, or a value that is not a bool, is history_rewrite.
stays_in_base, rewrites_speech, opens_unreadable, takes_ownership,
runs_model, translates, between_base_models, or dictates_movement missing
records as false.
True, or a value that is not a bool, is history_rewrite.
A returned node id or user id that is missing, not a plain string, or
empty is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
joins, installs, holds_sol, writes_balance, routes_sol, and stored stay
off the row.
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
It does not run a model, does not emit a translation, does not install,
and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_translation import (
    ObservationError,
    check_translation,
)

_TABLE = "live_translation"
_KIND = "translation"
_SCOPES = frozenset({"self", "node"})
_FALSE = (
    "stays_in_base",
    "rewrites_speech",
    "opens_unreadable",
    "takes_ownership",
    "runs_model",
    "translates",
    "between_base_models",
    "dictates_movement",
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
CREATE TABLE IF NOT EXISTS live_translation (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    scope TEXT NOT NULL,
    handler TEXT NOT NULL,
    place TEXT NOT NULL,
    for_self INTEGER NOT NULL,
    covers_connected INTEGER NOT NULL,
    small_ai_model INTEGER NOT NULL,
    improves_with_technology INTEGER NOT NULL,
    public_may_replace INTEGER NOT NULL,
    stays_in_base INTEGER NOT NULL,
    rewrites_speech INTEGER NOT NULL,
    opens_unreadable INTEGER NOT NULL,
    takes_ownership INTEGER NOT NULL,
    runs_model INTEGER NOT NULL,
    translates INTEGER NOT NULL,
    between_base_models INTEGER NOT NULL,
    dictates_movement INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (node_id, user_id, scope)
)
"""

_INSERT = """
INSERT INTO live_translation (
    kind,
    node_id,
    user_id,
    scope,
    handler,
    place,
    for_self,
    covers_connected,
    small_ai_model,
    improves_with_technology,
    public_may_replace,
    stays_in_base,
    rewrites_speech,
    opens_unreadable,
    takes_ownership,
    runs_model,
    translates,
    between_base_models,
    dictates_movement,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    user_id,
    scope,
    handler,
    place,
    for_self,
    covers_connected,
    small_ai_model,
    improves_with_technology,
    public_may_replace,
    stays_in_base,
    rewrites_speech,
    opens_unreadable,
    takes_ownership,
    runs_model,
    translates,
    between_base_models,
    dictates_movement,
    accepted,
    readable
FROM live_translation
WHERE node_id = ? AND user_id = ? AND scope = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_translation table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_translation_no_update",
        """
        CREATE TRIGGER live_translation_no_update
        BEFORE UPDATE ON live_translation
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_translation_no_delete",
        """
        CREATE TRIGGER live_translation_no_delete
        BEFORE DELETE ON live_translation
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


def _scope(accepted: dict[str, object]) -> str:
    if "scope" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["scope"]
    if type(value) is not str or value not in _SCOPES:
        raise ObservationError("history_rewrite")
    return value


def _plugin_word(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        return "plugin"
    value = accepted[field]
    if type(value) is not str or value != "plugin":
        raise ObservationError("history_rewrite")
    return "plugin"


def _fixed(accepted: dict[str, object], field: str, required: bool) -> int:
    if field not in accepted:
        return 1 if required else 0
    value = accepted[field]
    if type(value) is not bool or value is not required:
        raise ObservationError("history_rewrite")
    return 1 if required else 0


def _model(accepted: dict[str, object]) -> int:
    if "small_ai_model" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["small_ai_model"]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _translation_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    node_id = _plain(accepted, "node_id")
    user_id = _plain(accepted, "user_id")
    scope = _scope(accepted)
    handler = _plugin_word(accepted, "handler")
    place = _plugin_word(accepted, "place")
    for_self = _fixed(accepted, "for_self", scope == "self")
    covers = _fixed(accepted, "covers_connected", scope == "node")
    model = _model(accepted)
    improves = _fixed(accepted, "improves_with_technology", True)
    public = _fixed(accepted, "public_may_replace", True)
    closed = tuple(_fixed(accepted, field, False) for field in _FALSE)
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    return (
        kind,
        node_id,
        user_id,
        scope,
        handler,
        place,
        for_self,
        covers,
        model,
        improves,
        public,
        *closed,
        1,
        1,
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


def store_translation(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    user_id: object,
    handler: object,
    scope: object,
    small_ai_model: object,
    improves_with_technology: object,
    public_may_replace: object,
    stays_in_base: object,
    rewrites_speech: object,
    opens_unreadable: object,
    takes_ownership: object,
    runs_model: object,
    translates: object,
    between_base_models: object,
    dictates_movement: object,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same three do not write again."""
    accepted = check_translation(
        node_id=node_id,
        user_id=user_id,
        handler=handler,
        scope=scope,
        small_ai_model=small_ai_model,
        improves_with_technology=improves_with_technology,
        public_may_replace=public_may_replace,
        stays_in_base=stays_in_base,
        rewrites_speech=rewrites_speech,
        opens_unreadable=opens_unreadable,
        takes_ownership=takes_ownership,
        runs_model=runs_model,
        translates=translates,
        between_base_models=between_base_models,
        dictates_movement=dictates_movement,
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
    key = _translation_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
