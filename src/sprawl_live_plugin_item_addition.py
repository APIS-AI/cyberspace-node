"""Store one live plugin item addition after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
An addition is written only after check_plugin_definition_add accepts it.
This module does not copy those rules.
The check returns event item.definition_added.
It does not return kind, readable, stored, or an accepted bit.
This store does not add those columns.
This is not the plugin class row.
The table is live_plugin_item_addition.
live_plugin_item_class is the class reading.
live_item_definition is the inventory class.
This store does not write those tables and does not change them.
The row records event, plugin_id, target, definition_id, item_id,
affordances, attachment_slots, metadata_keys, class_unchanged,
fungible_unchanged, instances_unchanged, instances_destroyed,
item_fields_kept, ownership_unchanged, and quantity_unchanged.
The bools are integers.
The three lists are text.
A list is json.dumps with separators comma and colon.
The store compares the decoded lists.
definition_id and item_id are text or NULL.
NULL is the check's None.
holds_sol and writes_balance stay off the row.
The existing lists and the exists bits stay off the row.
They are inputs to the check.
Uniqueness is target, definition_id, item_id, and the three lists.
The same addition does not write again.
Another list, another target, another definition id, or another item
id is another row.
A missing definition id is NULL.
A missing item id is NULL.
NULL matches NULL when the store looks for the same addition.
There is no primary key and no synthetic id.
The bools stay on the row and are not the key.
A different bool for the same addition is history rewrite and leaves
the row.
class_unchanged, fungible_unchanged, ownership_unchanged, and
quantity_unchanged are true on every row.
instances_destroyed is false on every row.
instances_unchanged is true when the target is class and false when
the target is item.
item_fields_kept is true when the target is item and false when the
target is class.
A missing true bool records as true.
The return carries that recorded bool when the check left it off.
A missing instances_destroyed records as false.
A missing instances_unchanged records as true for a class and false
for an item.
A missing item_fields_kept records as true for an item and false for
a class.
False where the reading requires true, true where it requires false,
or a value that is not a bool, is history rewrite.
A missing event still records as item.definition_added.
The return carries that event when the check left it off.
An event that is not that plain string is history rewrite.
A string subclass of that event is history rewrite.
A missing plugin id, an empty plugin id, or a plugin id whose type is
not str is history rewrite.
A missing target is history rewrite.
A target that is not the plain string class or item is history rewrite.
A string subclass of a target is history rewrite.
A class target has a plain definition id and a NULL item id.
A returned item id that is not NULL on a class is history rewrite.
An item target has a plain item id.
The definition id on an item is NULL or a plain non-empty string.
A string subclass of either id is history rewrite.
An empty string is history rewrite.
A missing list records as [] only when the other lists still name a
new word.
The return carries that empty list when the check left it off.
All three empty is history rewrite.
A value that is not a list of plain non-empty unique strings, in the
order the check returned, is history rewrite.
A string subclass inside a list is history rewrite.
The check uses type is str for ids and list words.
A string subclass is not a string.
An empty plugin id, or a plugin id whose type is not str, is
plugin_missing.
plugin_enabled that is not a bool, or false, is plugin_off.
target that is not class or item is bad_target.
The check accepts target by equality.
A string subclass of class passes that check.
On the result, a target whose type is not str is history rewrite.
The store does not add a stricter input rule.
definition_exists or item_exists that is not a bool is bad_exists.
A class target with an empty definition id, or a definition id whose
type is not str, is id_missing.
A class target with definition_exists false is definition_missing.
A class target with an item id that is not None, including an empty
string, is item_not_on_class.
An item target with an empty item id, an item id whose type is not
str, or item_exists false is item_missing.
An item target with a definition id that is not None and is empty, or
whose type is not str, is id_missing.
An item target with a definition id and definition_exists false is
definition_missing.
An item target may leave definition_id None when definition_exists is
true or false.
affordances, attachment_slots, and metadata_keys that are not None and
are not a list of plain non-empty unique strings are bad_affordance,
bad_slot, and bad_metadata.
An existing list that is not None and is not a list of strings raises
that same code.
A new word that is already in the existing list is addition_present.
No new word across the three lists is nothing_added.
Those refusals write nothing.
The store keeps the check's defaults: definition_id None, item_id None,
and the six list arguments None.
plugin_enabled, target, definition_exists, and item_exists have no
defaults.
The store passes them through.
holds_sol, writes_balance, and a stored bit stay off the row.
The check returns holds_sol false and writes_balance false.
A missing one still records the row.
One that is not false is history rewrite.
A string subclass of one of them is history rewrite.
A result that names a balance, an internal economy, plugin object
semantics, or a fee is history rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The return leaves that false flag off.
holds_sol and writes_balance stay when the check returned them.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not change the class, does not destroy an instance, does not
install, and does not join.
It does not store a private key.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import json
import sqlite3

from sprawl_plugin_item_definition import (
    PluginItemDefinitionError,
    check_plugin_definition_add,
)

_TABLE = "live_plugin_item_addition"
_EVENT = "item.definition_added"
_TARGETS = frozenset({"class", "item"})
_LISTS = frozenset({5, 6, 7})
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
CREATE TABLE IF NOT EXISTS live_plugin_item_addition (
    event TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    target TEXT NOT NULL,
    definition_id TEXT,
    item_id TEXT,
    affordances TEXT NOT NULL,
    attachment_slots TEXT NOT NULL,
    metadata_keys TEXT NOT NULL,
    class_unchanged INTEGER NOT NULL,
    fungible_unchanged INTEGER NOT NULL,
    instances_unchanged INTEGER NOT NULL,
    instances_destroyed INTEGER NOT NULL,
    item_fields_kept INTEGER NOT NULL,
    ownership_unchanged INTEGER NOT NULL,
    quantity_unchanged INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_plugin_item_addition (
    event,
    plugin_id,
    target,
    definition_id,
    item_id,
    affordances,
    attachment_slots,
    metadata_keys,
    class_unchanged,
    fungible_unchanged,
    instances_unchanged,
    instances_destroyed,
    item_fields_kept,
    ownership_unchanged,
    quantity_unchanged
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_MATCH = """
SELECT
    event,
    plugin_id,
    target,
    definition_id,
    item_id,
    affordances,
    attachment_slots,
    metadata_keys,
    class_unchanged,
    fungible_unchanged,
    instances_unchanged,
    instances_destroyed,
    item_fields_kept,
    ownership_unchanged,
    quantity_unchanged
FROM live_plugin_item_addition
WHERE target = ? AND definition_id IS ? AND item_id IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_item_addition table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_item_addition_no_update",
        """
        CREATE TRIGGER live_plugin_item_addition_no_update
        BEFORE UPDATE ON live_plugin_item_addition
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_item_addition_no_delete",
        """
        CREATE TRIGGER live_plugin_item_addition_no_delete
        BEFORE DELETE ON live_plugin_item_addition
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


def _target(accepted: dict[str, object]) -> str:
    if "target" not in accepted:
        raise PluginItemDefinitionError("history_rewrite")
    value = accepted["target"]
    if type(value) is not str or value not in _TARGETS:
        raise PluginItemDefinitionError("history_rewrite")
    return value


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str or value == "":
        raise PluginItemDefinitionError("history_rewrite")
    return value


def _ids(accepted: dict[str, object], target: str) -> tuple[str | None, str | None]:
    if target == "class":
        definition_id = _plain(accepted, "definition_id")
        if "item_id" not in accepted or accepted["item_id"] is None:
            return definition_id, None
        raise PluginItemDefinitionError("history_rewrite")
    item_id = _plain(accepted, "item_id")
    if "definition_id" not in accepted or accepted["definition_id"] is None:
        return None, item_id
    return _optional_text(accepted["definition_id"]), item_id


def _required(accepted: dict[str, object], field: str, required: bool) -> int:
    if field not in accepted:
        return 1 if required else 0
    value = accepted[field]
    if type(value) is not bool or value is not required:
        raise PluginItemDefinitionError("history_rewrite")
    return 1 if required else 0


def _one_list(accepted: dict[str, object], field: str) -> list[str]:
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


def _lists(accepted: dict[str, object]) -> tuple[list[str], list[str], list[str]]:
    actions = _one_list(accepted, "affordances")
    slots = _one_list(accepted, "attachment_slots")
    keys = _one_list(accepted, "metadata_keys")
    if not actions and not slots and not keys:
        raise PluginItemDefinitionError("history_rewrite")
    return actions, slots, keys


def _encoded(words: list[str]) -> str:
    return json.dumps(words, separators=(",", ":"))


def _addition_key(accepted: dict[str, object]) -> tuple[object, ...]:
    target = _target(accepted)
    actions, slots, keys = _lists(accepted)
    definition_id, item_id = _ids(accepted, target)
    return (
        _event(accepted),
        _plain(accepted, "plugin_id"),
        target,
        definition_id,
        item_id,
        _encoded(actions),
        _encoded(slots),
        _encoded(keys),
        _required(accepted, "class_unchanged", True),
        _required(accepted, "fungible_unchanged", True),
        _required(accepted, "instances_unchanged", target == "class"),
        _required(accepted, "instances_destroyed", False),
        _required(accepted, "item_fields_kept", target == "item"),
        _required(accepted, "ownership_unchanged", True),
        _required(accepted, "quantity_unchanged", True),
    )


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


def _lists_same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    return all(_decoded(row[index]) == _decoded(key[index]) for index in _LISTS)


_PUBLIC = (
    "event",
    "plugin_id",
    "target",
    "definition_id",
    "item_id",
    "affordances",
    "attachment_slots",
    "metadata_keys",
    "class_unchanged",
    "fungible_unchanged",
    "instances_unchanged",
    "instances_destroyed",
    "item_fields_kept",
    "ownership_unchanged",
    "quantity_unchanged",
)
_BOOLS = frozenset({
    "class_unchanged",
    "fungible_unchanged",
    "instances_unchanged",
    "instances_destroyed",
    "item_fields_kept",
    "ownership_unchanged",
    "quantity_unchanged",
})
_LIST_NAMES = frozenset({"affordances", "attachment_slots", "metadata_keys"})


def _matches(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> list[tuple[object, ...]]:
    if not _table_exists(conn):
        return []
    return list(conn.execute(_MATCH, (key[2], key[3], key[4])))


def _returned(
    accepted: dict[str, object],
    key: tuple[object, ...],
) -> dict[str, object]:
    result = dict(accepted)
    for index, name in enumerate(_PUBLIC):
        if name in result:
            continue
        value = key[index]
        if name in _LIST_NAMES and type(value) is str:
            result[name] = json.loads(value)
        elif name in _BOOLS:
            result[name] = bool(value)
        else:
            result[name] = value
    for name in _OFF:
        if name in {"holds_sol", "writes_balance"}:
            continue
        if name in result and result[name] is False:
            result.pop(name)
    return result


def store_plugin_definition_add(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    plugin_enabled: object,
    target: object,
    definition_exists: object,
    item_exists: object,
    definition_id: object = None,
    item_id: object = None,
    affordances: object = None,
    attachment_slots: object = None,
    metadata_keys: object = None,
    existing_affordances: object = None,
    existing_slots: object = None,
    existing_metadata_keys: object = None,
) -> dict[str, object]:
    """Store one accepted addition. The same addition does not write again."""
    accepted = check_plugin_definition_add(
        plugin_id=plugin_id,
        plugin_enabled=plugin_enabled,
        target=target,
        definition_exists=definition_exists,
        item_exists=item_exists,
        definition_id=definition_id,
        item_id=item_id,
        affordances=affordances,
        attachment_slots=attachment_slots,
        metadata_keys=metadata_keys,
        existing_affordances=existing_affordances,
        existing_slots=existing_slots,
        existing_metadata_keys=existing_metadata_keys,
    )
    _no_balance(accepted)
    key = _addition_key(accepted)
    found = False
    for row in _matches(conn, key):
        if not _lists_same(row, key):
            continue
        if not _same(row, key):
            raise PluginItemDefinitionError("history_rewrite")
        found = True
    if found:
        return _returned(accepted, key)
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return _returned(accepted, key)
