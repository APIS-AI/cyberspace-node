"""Store one live plugin class after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin class is written only after check_plugin_class accepts it.
This module does not copy those rules.
The check returns event item.definition_created.
It does not return kind, readable, stored, or an accepted bit.
This store does not add those columns.
This is not the plugin code share row.
The table is live_plugin_item_class.
live_item_definition is the inventory class in sprawl_live_inventory.py.
This store does not write that table and does not change it.
The row records event, plugin_id, creator_ref, definition_id, name,
definition_type, is_fungible, definition_state, affordances,
attachment_slots, max_supply, may_mint, instances_created, and
instances_destroyed.
is_fungible, may_mint, instances_created, and instances_destroyed are
integers.
affordances and attachment_slots are text.
A list is json.dumps with separators comma and colon.
An empty list is [].
The store compares the decoded lists.
max_supply is an integer or NULL.
credit_is_balance is an integer or NULL.
It is not a second balance column.
holds_sol and writes_balance stay off the row.
Uniqueness is definition_id.
The same definition id does not write again.
Another definition id is another row.
definition_id is never NULL.
plugin_id, creator_ref, name, definition_type, and definition_state are
never NULL.
The other fields stay on the row and are not the key.
A different one of those for the same definition id is history_rewrite
and leaves the row.
The check sets creator_ref to the plugin id.
A returned creator_ref that is missing, not that plain plugin id, or a
string subclass is history_rewrite.
A missing event still records as item.definition_created.
An event that is not that plain string is history_rewrite.
A string subclass of that event is history_rewrite.
is_fungible missing is history_rewrite.
It is the bool the check returned, stored as 0 or 1.
A value that is not a bool is history_rewrite.
definition_state missing is history_rewrite.
It is one of active, deprecated, suspended, and retired.
A string subclass is history_rewrite.
may_mint missing records as true when the state is active and false
otherwise.
A value that is not that bool is history_rewrite.
instances_created or instances_destroyed missing records as false.
True, or a value that is not a bool, is history_rewrite.
affordances or attachment_slots missing records as [].
A value that is not a list of plain non-empty unique strings, in the
order the check returned, is history_rewrite.
A string subclass inside a list is history_rewrite.
max_supply missing records as NULL.
NULL is the check's None.
A bool is not an int.
A returned max_supply that is not None and is not a non-negative int is
history_rewrite.
A service token returns credit_is_balance false.
On a service token, missing records as false, and true or a value that
is not a bool is history_rewrite.
On any other type the check does not return credit_is_balance.
Missing records as NULL.
A present value on a non-token is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults, including definition_state active,
affordances None, attachment_slots None, and max_supply None.
plugin_enabled has no default.
The store passes it through.
holds_sol, writes_balance, and a stored bit stay off the row.
The check returns holds_sol false and writes_balance false.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object
semantics, or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
credit_is_balance false on a service token stays on the row as 0.
It is not that closed flag.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not create an instance, does not install, and does not join.
It does not store a private key.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_plugin_item_definition import (
    PluginItemDefinitionError,
    check_plugin_class,
)

_TABLE = "live_plugin_item_class"
_EVENT = "item.definition_created"
_STATES = frozenset({"active", "deprecated", "suspended", "retired"})
_LISTS = frozenset({8, 9})
_OFF = (
    "holds_sol",
    "writes_balance",
    "stored",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_item_class (
    event TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    creator_ref TEXT NOT NULL,
    definition_id TEXT NOT NULL,
    name TEXT NOT NULL,
    definition_type TEXT NOT NULL,
    is_fungible INTEGER NOT NULL,
    definition_state TEXT NOT NULL,
    affordances TEXT NOT NULL,
    attachment_slots TEXT NOT NULL,
    max_supply INTEGER,
    may_mint INTEGER NOT NULL,
    instances_created INTEGER NOT NULL,
    instances_destroyed INTEGER NOT NULL,
    credit_is_balance INTEGER,
    PRIMARY KEY (definition_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_item_class (
    event,
    plugin_id,
    creator_ref,
    definition_id,
    name,
    definition_type,
    is_fungible,
    definition_state,
    affordances,
    attachment_slots,
    max_supply,
    may_mint,
    instances_created,
    instances_destroyed,
    credit_is_balance
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    event,
    plugin_id,
    creator_ref,
    definition_id,
    name,
    definition_type,
    is_fungible,
    definition_state,
    affordances,
    attachment_slots,
    max_supply,
    may_mint,
    instances_created,
    instances_destroyed,
    credit_is_balance
FROM live_plugin_item_class
WHERE definition_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_item_class table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_item_class_no_update",
        """
        CREATE TRIGGER live_plugin_item_class_no_update
        BEFORE UPDATE ON live_plugin_item_class
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_item_class_no_delete",
        """
        CREATE TRIGGER live_plugin_item_class_no_delete
        BEFORE DELETE ON live_plugin_item_class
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
            raise PluginItemDefinitionError("history_rewrite")


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise PluginItemDefinitionError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise PluginItemDefinitionError("history_rewrite")
    return value


def _event(accepted: dict[str, object]) -> str:
    if "event" not in accepted:
        return _EVENT
    value = accepted["event"]
    if type(value) is not str or value != _EVENT:
        raise PluginItemDefinitionError("history_rewrite")
    return _EVENT


def _fungible(accepted: dict[str, object]) -> int:
    if "is_fungible" not in accepted:
        raise PluginItemDefinitionError("history_rewrite")
    value = accepted["is_fungible"]
    if type(value) is not bool:
        raise PluginItemDefinitionError("history_rewrite")
    return 1 if value else 0


def _state(accepted: dict[str, object]) -> str:
    if "definition_state" not in accepted:
        raise PluginItemDefinitionError("history_rewrite")
    value = accepted["definition_state"]
    if type(value) is not str or value not in _STATES:
        raise PluginItemDefinitionError("history_rewrite")
    return value


def _may_mint(accepted: dict[str, object], state: str) -> int:
    required = state == "active"
    if "may_mint" not in accepted:
        return 1 if required else 0
    value = accepted["may_mint"]
    if type(value) is not bool or value is not required:
        raise PluginItemDefinitionError("history_rewrite")
    return 1 if required else 0


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise PluginItemDefinitionError("history_rewrite")
    return 0


def _word_list(accepted: dict[str, object], field: str) -> list[str]:
    if field not in accepted:
        return []
    value = accepted[field]
    if type(value) is not list:
        raise PluginItemDefinitionError("history_rewrite")
    words: list[str] = []
    seen: set[str] = set()
    for item in value:
        if type(item) is not str or item == "" or item in seen:
            raise PluginItemDefinitionError("history_rewrite")
        seen.add(item)
        words.append(item)
    return words


def _supply(accepted: dict[str, object]) -> int | None:
    if "max_supply" not in accepted:
        return None
    value = accepted["max_supply"]
    if value is None:
        return None
    if type(value) is not int or value < 0:
        raise PluginItemDefinitionError("history_rewrite")
    return value


def _credit(accepted: dict[str, object], definition_type: str) -> int | None:
    present = "credit_is_balance" in accepted
    if definition_type == "service_token":
        if not present:
            return 0
        value = accepted["credit_is_balance"]
        if type(value) is not bool or value is not False:
            raise PluginItemDefinitionError("history_rewrite")
        return 0
    if present:
        raise PluginItemDefinitionError("history_rewrite")
    return None


def _encoded(words: list[str]) -> str:
    return json.dumps(words, separators=(",", ":"))


def _class_key(accepted: dict[str, object]) -> tuple[object, ...]:
    plugin_id = _plain(accepted, "plugin_id")
    creator_ref = _plain(accepted, "creator_ref")
    if creator_ref != plugin_id:
        raise PluginItemDefinitionError("history_rewrite")
    state = _state(accepted)
    definition_type = _plain(accepted, "definition_type")
    return (
        _event(accepted),
        plugin_id,
        creator_ref,
        _plain(accepted, "definition_id"),
        _plain(accepted, "name"),
        definition_type,
        _fungible(accepted),
        state,
        _encoded(_word_list(accepted, "affordances")),
        _encoded(_word_list(accepted, "attachment_slots")),
        _supply(accepted),
        _may_mint(accepted, state),
        _false_bit(accepted, "instances_created"),
        _false_bit(accepted, "instances_destroyed"),
        _credit(accepted, definition_type),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[3],)).fetchone()


def _decoded(value: object) -> object:
    if type(value) is not str:
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        found = row[index]
        if index in _LISTS:
            if _decoded(found) != _decoded(expected):
                return False
        elif found != expected:
            return False
    return True


def store_plugin_class(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    plugin_enabled: object,
    definition_id: object,
    name: object,
    definition_type: object,
    is_fungible: object,
    affordances: object = None,
    attachment_slots: object = None,
    definition_state: object = "active",
    max_supply: object = None,
) -> dict[str, object]:
    """Store one accepted class. The same definition id does not write again."""
    accepted = check_plugin_class(
        plugin_id=plugin_id,
        plugin_enabled=plugin_enabled,
        definition_id=definition_id,
        name=name,
        definition_type=definition_type,
        is_fungible=is_fungible,
        affordances=affordances,
        attachment_slots=attachment_slots,
        definition_state=definition_state,
        max_supply=max_supply,
    )
    _no_balance(accepted)
    key = _class_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise PluginItemDefinitionError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
