"""Store one live inventory document after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_inventory_document accepts it.
This module does not copy those rules.
The check returns kind inventory_document, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
The table is live_inventory_document.
This is not live_inventory_edit.
This store does not call that store.
The edit row is not replaced.
The check does not create the package.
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
package_path stays on the row as client/plugins/packages/document
and is not the key.
A missing package_path still records as that path.
A package_path that is not that plain string is history_rewrite.
A string subclass of that path is history_rewrite.
template_text stays on the row as empty text and is not the key.
A missing template_text still records as empty text.
A template_text that is not the empty plain string is history_rewrite.
editor stays on the row as text and is not the key.
A missing editor still records as text.
An editor that is not that plain string is history_rewrite.
built stays on the row as false and is not the key.
A missing built still records as false.
True built, or a built that is not a bool, is history_rewrite.
A different package_path, template_text, editor, or built for the same four
is history_rewrite.
creates_package stays off the row.
A planted creates_package is history_rewrite.
A null creates_package still records the row and stays off it.
joins stays off the row.
holds_sol, writes_balance, and routes_sol stay off the row.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not create the package.
It does not join.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_inventory_document import ObservationError, check_inventory_document

_TABLE = "live_inventory_document"
_KIND = "inventory_document"
_PACKAGE = "client/plugins/packages/document"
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
_PLANTED = ("creates_package",)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_inventory_document (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    definition_id TEXT NOT NULL,
    installed INTEGER NOT NULL,
    enabled INTEGER NOT NULL,
    package_path TEXT NOT NULL,
    template_text TEXT NOT NULL,
    editor TEXT NOT NULL,
    built INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_inventory_document (
    kind,
    plugin_id,
    definition_id,
    installed,
    enabled,
    package_path,
    template_text,
    editor,
    built,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    definition_id,
    installed,
    enabled,
    package_path,
    template_text,
    editor,
    built,
    accepted,
    readable
FROM live_inventory_document
WHERE plugin_id = ?
  AND definition_id = ?
  AND installed = ?
  AND enabled = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_inventory_document table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_inventory_document_no_update",
        """
        CREATE TRIGGER live_inventory_document_no_update
        BEFORE UPDATE ON live_inventory_document
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_inventory_document_no_delete",
        """
        CREATE TRIGGER live_inventory_document_no_delete
        BEFORE DELETE ON live_inventory_document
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


def _planted_off(accepted: dict[str, object]) -> None:
    for name in _PLANTED:
        if name not in accepted:
            continue
        if accepted[name] is not None:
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


def _plain(accepted: dict[str, object], field: str, expected: str) -> str:
    if field not in accepted:
        return expected
    value = accepted[field]
    if type(value) is not str or value != expected:
        raise ObservationError("history_rewrite")
    return expected


def _built(accepted: dict[str, object]) -> int:
    if "built" not in accepted:
        return 0
    value = accepted["built"]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _document_key(accepted: dict[str, object]) -> tuple[object, ...]:
    installed = _key_bit(accepted, "installed")
    enabled = _key_bit(accepted, "enabled")
    if enabled and not installed:
        raise ObservationError("history_rewrite")
    return (
        _row_kind(accepted),
        _text(accepted, "plugin_id"),
        _text(accepted, "definition_id"),
        installed,
        enabled,
        _plain(accepted, "package_path", _PACKAGE),
        _plain(accepted, "template_text", ""),
        _plain(accepted, "editor", "text"),
        _built(accepted),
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


def store_inventory_document(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    definition_id: object,
    package_path: object,
    template_text: object,
    editor: object,
    installed: object,
    enabled: object,
    creates_package: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted document. The same four do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_inventory_document(
        plugin_id=plugin_id,
        definition_id=definition_id,
        package_path=package_path,
        template_text=template_text,
        editor=editor,
        installed=installed,
        enabled=enabled,
        creates_package=creates_package,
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
    _planted_off(accepted)
    key = _document_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
