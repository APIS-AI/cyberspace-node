"""Store one live inventory type gate after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_inventory_type_gate accepts it.
This module does not copy those rules.
The check returns kind inventory_type_gate, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_inventory_type_gate.
This is not live_inventory_document.
This store does not call that store.
The document row is not replaced.
The check does not install.
plugin_id, definition_id, installed, and enabled stay on the row and are the key.
A missing plugin_id or definition_id is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
installed is a bool.
A missing installed is history_rewrite.
An installed that is not a bool is history_rewrite.
enabled is a bool.
A missing enabled is history_rewrite.
An enabled that is not a bool is history_rewrite.
enabled is true only when installed is true.
An enabled that is true while installed is false is history_rewrite.
The same four do not write again.
A different plugin, definition, installed bit, or enabled bit is another row.
A whitespace plugin is its own row.
A whitespace definition is its own row.
owner_plugin_id stays on the row and equals plugin_id.
It is not the key.
A missing owner_plugin_id still records as that plugin_id.
An owner_plugin_id that is not that plain plugin_id is history_rewrite.
A string subclass of that owner is history_rewrite.
create stays on the row and is not the key.
It is true only when installed and enabled are both true.
A missing create still records as that bit.
A create that is not a bool is history_rewrite.
A create that does not match those bits is history_rewrite.
edit stays on the row and is not the key.
It is true only when installed and enabled are both true.
A missing edit still records as that bit.
An edit that is not a bool is history_rewrite.
An edit that does not match those bits is history_rewrite.
entries_stay, bytes_readable, copy_stays, and move_stays stay on the row as true
and are not the key.
A missing one of those still records as true.
False for one of those, or one of those that is not a bool, is history_rewrite.
A different owner_plugin_id, create, edit, entries_stay, bytes_readable,
copy_stays, or move_stays for the same four is history_rewrite.
joins stays off the row.
holds_sol, writes_balance, and routes_sol stay off the row.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not install.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_type_gate import ObservationError, check_inventory_type_gate

_TABLE = "live_inventory_type_gate"
_KIND = "inventory_type_gate"
_OFF = (
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "stored",
    "stores",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
    "closed",
)
_STAYS = (
    "entries_stay",
    "bytes_readable",
    "copy_stays",
    "move_stays",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_inventory_type_gate (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    definition_id TEXT NOT NULL,
    installed INTEGER NOT NULL,
    enabled INTEGER NOT NULL,
    owner_plugin_id TEXT NOT NULL,
    "create" INTEGER NOT NULL,
    "edit" INTEGER NOT NULL,
    entries_stay INTEGER NOT NULL,
    bytes_readable INTEGER NOT NULL,
    copy_stays INTEGER NOT NULL,
    move_stays INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_inventory_type_gate (
    kind,
    plugin_id,
    definition_id,
    installed,
    enabled,
    owner_plugin_id,
    "create",
    "edit",
    entries_stay,
    bytes_readable,
    copy_stays,
    move_stays,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    definition_id,
    installed,
    enabled,
    owner_plugin_id,
    "create",
    "edit",
    entries_stay,
    bytes_readable,
    copy_stays,
    move_stays,
    accepted,
    readable
FROM live_inventory_type_gate
WHERE plugin_id = ?
  AND definition_id = ?
  AND installed = ?
  AND enabled = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_type_gate table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_type_gate_no_update",
        """
        CREATE TRIGGER live_inventory_type_gate_no_update
        BEFORE UPDATE ON live_inventory_type_gate
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_type_gate_no_delete",
        """
        CREATE TRIGGER live_inventory_type_gate_no_delete
        BEFORE DELETE ON live_inventory_type_gate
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


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 1
    value = accepted[field]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _key_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _owner(accepted: dict[str, object], plugin: str) -> str:
    if "owner_plugin_id" not in accepted:
        return plugin
    value = accepted["owner_plugin_id"]
    if type(value) is not str or value != plugin:
        raise ObservationError("history_rewrite")
    return plugin


def _offered(accepted: dict[str, object], field: str, available: bool) -> int:
    if field not in accepted:
        return 1 if available else 0
    value = accepted[field]
    if type(value) is not bool or value is not available:
        raise ObservationError("history_rewrite")
    return 1 if available else 0


def _gate_key(accepted: dict[str, object]) -> tuple[object, ...]:
    plugin = _text(accepted, "plugin_id")
    installed = _key_bit(accepted, "installed")
    enabled = _key_bit(accepted, "enabled")
    if enabled and not installed:
        raise ObservationError("history_rewrite")
    available = bool(installed and enabled)
    return (
        _row_kind(accepted),
        plugin,
        _text(accepted, "definition_id"),
        installed,
        enabled,
        _owner(accepted, plugin),
        _offered(accepted, "create", available),
        _offered(accepted, "edit", available),
        *(_bit(accepted, field) for field in _STAYS),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:5]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_inventory_type_gate(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    definition_id: object,
    owner_plugin_id: object,
    installed: object,
    enabled: object,
    entries_stay: object,
    bytes_readable: object,
    copy_stays: object,
    move_stays: object,
    create: object,
    edit: object,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted gate. The same four do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_inventory_type_gate(
        plugin_id=plugin_id,
        definition_id=definition_id,
        owner_plugin_id=owner_plugin_id,
        installed=installed,
        enabled=enabled,
        entries_stay=entries_stay,
        bytes_readable=bytes_readable,
        copy_stays=copy_stays,
        move_stays=move_stays,
        create=create,
        edit=edit,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _gate_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
