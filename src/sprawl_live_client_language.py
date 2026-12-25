"""Store one live client language reading after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A client language reading is written only after check_client_language accepts it.
This module does not copy those rules.
The check returns kind client_language, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin code share row.
A missing kind still records the row.
A plain kind of client_language is the same row.
A kind that is not client_language returns without a write.
A kind that is a string subclass of client_language is history_rewrite.
A kind that is a string subclass of another word returns without a write.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool returns without a write.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
Section 23 is the user's client language, and model plugins for messages
and voice.
client_ui and client_text are client surfaces.
messages and voice are stream plugins.
The user controls a client surface, or they make a plugin, or they use a plugin.
way is control, make, or use.
Controlling a client surface is the client, and it is not itself a model.
A plugin they make or use may be a model, and the model does not have to
be chosen.
The protocol does not pick a language.
A node does not dictate the client.
Replacing a plugin does not remove that control.
Messages and voice are plugins.
The user may make or use that plugin.
Neither one sets the client language, and neither one is how the user
controls the client.
way control is refused on a stream.
The original stays.
A translation does not open what that user cannot already read, and it
does not take ownership.
The check does not run a model, does not emit a translation, does not
change the UI, does not install, and does not join.
The row records node_id, user_id, surface, way, language, handler,
client_surface, stream_plugin, user_can_control, ai_model_plugin, universal,
protocol_picks_language, sets_client_language, node_dictates_client,
rewrites_original, original_stays, opens_unreadable, takes_ownership,
removes_control, control_kept, stays_in_base, improves_with_technology,
public_may_replace, runs_model, translates, changes_ui, between_base_models,
and dictates_movement, plus the accepted bit and that the row is readable.
The bools are integers.
way and language are text and may be NULL.
NULL is not an empty string.
Uniqueness is node_id, user_id, surface, and way.
The same four do not write again.
There is no primary key, because a NULL way has to match itself.
The read uses IS for way.
client_ui, client_text, messages, and voice are different rows.
On a client surface, control, make, and use are different rows.
On a stream, NULL, make, and use are different rows.
Another user is another row.
Another node is another row.
language stays on the row and is not the key.
ai_model_plugin stays on the row and is not the key.
handler and the other bools stay on the row and are not the key.
A different language, a different ai_model_plugin, a different handler, or
a different one of those bools for the same four is history_rewrite and
leaves the row.
A missing surface is history_rewrite.
A surface that is not the plain string client_ui, client_text, messages,
or voice is history_rewrite.
A returned surface that is a string subclass is history_rewrite.
A missing way is history_rewrite.
None is NULL.
A client reading whose returned way is NULL is history_rewrite.
A stream reading whose returned way is control is history_rewrite.
A way that is not NULL and not the plain string control, make, or use is
history_rewrite.
A returned way that is a string subclass is history_rewrite.
A missing language is history_rewrite.
None is NULL.
A language that is not NULL and is not a plain non-empty string is
history_rewrite.
A returned language that is a string subclass is history_rewrite.
An empty language is history_rewrite.
A returned node id or user id that is missing, not a plain string, or
empty is history_rewrite.
client_surface missing records as true on client_ui and client_text, and
as false on messages and voice.
stream_plugin missing records as the opposite.
user_can_control missing records as the same bool as client_surface.
A value that is not that bool, or not a bool, is history_rewrite.
handler missing records as client when the surface is a client surface and
the way is control.
Otherwise a missing handler records as plugin.
A value that is not that plain string is history_rewrite.
A returned handler that is a string subclass is history_rewrite.
On way control, ai_model_plugin missing records as false.
True, or a value that is not a bool, is history_rewrite.
On any other accepted way, including NULL, ai_model_plugin is not fixed.
A missing one is history_rewrite.
A value that is not a bool is history_rewrite.
universal, improves_with_technology, public_may_replace, original_stays, or
control_kept missing records as true.
False, or a value that is not a bool, is history_rewrite.
protocol_picks_language, sets_client_language, node_dictates_client,
rewrites_original, opens_unreadable, takes_ownership, removes_control,
stays_in_base, runs_model, translates, changes_ui, between_base_models, or
dictates_movement missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults, including way None, handler None,
and language None.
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
It does not change the client, does not run a model, does not emit a
translation, does not install, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_client_language import (
    ObservationError,
    check_client_language,
)

_TABLE = "live_client_language"
_KIND = "client_language"
_CLIENT = frozenset({"client_ui", "client_text"})
_SURFACES = _CLIENT | frozenset({"messages", "voice"})
_WAYS = frozenset({"control", "make", "use"})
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
CREATE TABLE IF NOT EXISTS live_client_language (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    surface TEXT NOT NULL,
    way TEXT,
    language TEXT,
    handler TEXT NOT NULL,
    client_surface INTEGER NOT NULL,
    stream_plugin INTEGER NOT NULL,
    user_can_control INTEGER NOT NULL,
    ai_model_plugin INTEGER NOT NULL,
    universal INTEGER NOT NULL,
    protocol_picks_language INTEGER NOT NULL,
    sets_client_language INTEGER NOT NULL,
    node_dictates_client INTEGER NOT NULL,
    rewrites_original INTEGER NOT NULL,
    original_stays INTEGER NOT NULL,
    opens_unreadable INTEGER NOT NULL,
    takes_ownership INTEGER NOT NULL,
    removes_control INTEGER NOT NULL,
    control_kept INTEGER NOT NULL,
    stays_in_base INTEGER NOT NULL,
    improves_with_technology INTEGER NOT NULL,
    public_may_replace INTEGER NOT NULL,
    runs_model INTEGER NOT NULL,
    translates INTEGER NOT NULL,
    changes_ui INTEGER NOT NULL,
    between_base_models INTEGER NOT NULL,
    dictates_movement INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_client_language (
    kind,
    node_id,
    user_id,
    surface,
    way,
    language,
    handler,
    client_surface,
    stream_plugin,
    user_can_control,
    ai_model_plugin,
    universal,
    protocol_picks_language,
    sets_client_language,
    node_dictates_client,
    rewrites_original,
    original_stays,
    opens_unreadable,
    takes_ownership,
    removes_control,
    control_kept,
    stays_in_base,
    improves_with_technology,
    public_may_replace,
    runs_model,
    translates,
    changes_ui,
    between_base_models,
    dictates_movement,
    accepted,
    readable
) VALUES (
    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?, ?, ?
)
"""

_READ = """
SELECT
    kind,
    node_id,
    user_id,
    surface,
    way,
    language,
    handler,
    client_surface,
    stream_plugin,
    user_can_control,
    ai_model_plugin,
    universal,
    protocol_picks_language,
    sets_client_language,
    node_dictates_client,
    rewrites_original,
    original_stays,
    opens_unreadable,
    takes_ownership,
    removes_control,
    control_kept,
    stays_in_base,
    improves_with_technology,
    public_may_replace,
    runs_model,
    translates,
    changes_ui,
    between_base_models,
    dictates_movement,
    accepted,
    readable
FROM live_client_language
WHERE node_id = ? AND user_id = ? AND surface = ? AND way IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_client_language table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_client_language_no_update",
        """
        CREATE TRIGGER live_client_language_no_update
        BEFORE UPDATE ON live_client_language
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_client_language_no_delete",
        """
        CREATE TRIGGER live_client_language_no_delete
        BEFORE DELETE ON live_client_language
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


def _surface(accepted: dict[str, object]) -> str:
    if "surface" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["surface"]
    if type(value) is not str or value not in _SURFACES:
        raise ObservationError("history_rewrite")
    return value


def _way(accepted: dict[str, object], surface: str) -> str | None:
    if "way" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["way"]
    if value is None:
        if surface in _CLIENT:
            raise ObservationError("history_rewrite")
        return None
    if type(value) is not str or value not in _WAYS:
        raise ObservationError("history_rewrite")
    if surface not in _CLIENT and value == "control":
        raise ObservationError("history_rewrite")
    return value


def _language(accepted: dict[str, object]) -> str | None:
    if "language" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["language"]
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _handler(
    accepted: dict[str, object],
    surface: str,
    way: str | None,
) -> str:
    expected = "client" if surface in _CLIENT and way == "control" else "plugin"
    if "handler" not in accepted:
        return expected
    value = accepted["handler"]
    if type(value) is not str or value != expected:
        raise ObservationError("history_rewrite")
    return expected


def _model(accepted: dict[str, object], way: str | None) -> int:
    if way == "control":
        if "ai_model_plugin" not in accepted:
            return 0
        value = accepted["ai_model_plugin"]
        if type(value) is not bool or value is not False:
            raise ObservationError("history_rewrite")
        return 0
    if "ai_model_plugin" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["ai_model_plugin"]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _flag(accepted: dict[str, object], field: str, required: bool) -> int:
    if field not in accepted:
        return 1 if required else 0
    value = accepted[field]
    if type(value) is not bool or value is not required:
        raise ObservationError("history_rewrite")
    return 1 if required else 0


def _client_language_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    node_id = _plain(accepted, "node_id")
    user_id = _plain(accepted, "user_id")
    surface = _surface(accepted)
    way = _way(accepted, surface)
    language = _language(accepted)
    handler = _handler(accepted, surface, way)
    client = surface in _CLIENT
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    return (
        kind,
        node_id,
        user_id,
        surface,
        way,
        language,
        handler,
        _flag(accepted, "client_surface", client),
        _flag(accepted, "stream_plugin", not client),
        _flag(accepted, "user_can_control", client),
        _model(accepted, way),
        _flag(accepted, "universal", True),
        _flag(accepted, "protocol_picks_language", False),
        _flag(accepted, "sets_client_language", False),
        _flag(accepted, "node_dictates_client", False),
        _flag(accepted, "rewrites_original", False),
        _flag(accepted, "original_stays", True),
        _flag(accepted, "opens_unreadable", False),
        _flag(accepted, "takes_ownership", False),
        _flag(accepted, "removes_control", False),
        _flag(accepted, "control_kept", True),
        _flag(accepted, "stays_in_base", False),
        _flag(accepted, "improves_with_technology", True),
        _flag(accepted, "public_may_replace", True),
        _flag(accepted, "runs_model", False),
        _flag(accepted, "translates", False),
        _flag(accepted, "changes_ui", False),
        _flag(accepted, "between_base_models", False),
        _flag(accepted, "dictates_movement", False),
        1,
        1,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1], key[2], key[3], key[4])).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_client_language(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    user_id: object,
    surface: object,
    universal: object,
    way: object = None,
    handler: object = None,
    language: object = None,
    ai_model_plugin: object = False,
    protocol_picks_language: object = False,
    node_dictates_client: object = False,
    sets_client_language: object = False,
    rewrites_original: object = False,
    opens_unreadable: object = False,
    takes_ownership: object = False,
    removes_control: object = False,
    stays_in_base: object = False,
    improves_with_technology: object = True,
    runs_model: object = False,
    translates: object = False,
    changes_ui: object = False,
    between_base_models: object = False,
    dictates_movement: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same four do not write again."""
    accepted = check_client_language(
        node_id=node_id,
        user_id=user_id,
        surface=surface,
        universal=universal,
        way=way,
        handler=handler,
        language=language,
        ai_model_plugin=ai_model_plugin,
        protocol_picks_language=protocol_picks_language,
        node_dictates_client=node_dictates_client,
        sets_client_language=sets_client_language,
        rewrites_original=rewrites_original,
        opens_unreadable=opens_unreadable,
        takes_ownership=takes_ownership,
        removes_control=removes_control,
        stays_in_base=stays_in_base,
        improves_with_technology=improves_with_technology,
        runs_model=runs_model,
        translates=translates,
        changes_ui=changes_ui,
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
    key = _client_language_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
