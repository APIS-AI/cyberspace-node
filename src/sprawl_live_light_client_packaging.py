"""Store one live light-client packaging reading after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A reading is written only after check_light_client_packaging accepts it.
This module does not copy those rules.
The check returns kind light_client_packaging, readable true, and stored
false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin code share row.
A missing kind still records the row.
A plain kind is the same row.
A kind that is not light client packaging returns without a write.
A string subclass of light_client_packaging is history_rewrite.
A string subclass of another word returns without a write.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool returns without a write.
A missing stored bit still records the row.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
The row does not have a stored column.
Section 17 is the light client's current plugin packaging.
Surfaces are runtime, process, reach, dependency, catalog, and schema.
execution.runtime is python or executable.
An executable artifact is elf.
A script, a link, a setuid file, or a second hard link is not_one_elf.
Python names no elf.
A process is subprocess_json_pipe inside bubblewrap, and network_access
is none.
manifest_only, host_python, and debug start no process.
A missing bwrap or a namespace failure does not start an unsandboxed
process.
A socket is not the network.
network.fetch, files.read, files.write, and files.list are the host
actions, and the sandbox mounts only that plugin's data directory.
A dependency names another plugin for presence and order and does not
copy grants, files, or credentials.
An object control-surface catalog is not the host catalog and is not an
action.execute action.
Publishing the schema does not grant the action.
The check does not start a process and does not freeze the wider rules.
The row records plugin_id, surface, runtime, artifact, pipe,
inside_bubblewrap, bwrap_missing, namespace_failed, network_access,
host_action, mounts_only_data_dir, dependency_id,
for_presence_and_order, catalog, is_host_catalog, and publishes_schema,
plus the accepted bit and that the row is readable.
A None from the check is an empty string on the row.
Empty is not a second value.
The seven bool columns are integers.
Uniqueness is plugin_id, surface, runtime, artifact, pipe,
inside_bubblewrap, bwrap_missing, namespace_failed, network_access,
host_action, dependency_id, and catalog.
The same twelve do not write again.
mounts_only_data_dir is true only on a reach row.
for_presence_and_order is true only on a dependency row.
is_host_catalog is false on every row.
publishes_schema is true only on a schema row.
Those four stay on the row and are not the key.
A missing one still records the row as that surface's value.
One that is not that value is history_rewrite and leaves the row.
The check uses type is str.
A string subclass is not a string.
An empty plugin id is plugin_id_missing.
A surface that is not one of the six is bad_surface.
Those refusals write nothing.
The store does not add a stricter input rule.
A returned plugin id or surface that is missing, not a plain string,
or not an accepted surface is history_rewrite.
A returned runtime, artifact, pipe, network access, host action,
dependency id, or catalog that is a string subclass is history_rewrite.
inside_bubblewrap, bwrap_missing, and namespace_failed are part of the
key.
A missing one of those three, or one that is not a bool, is
history_rewrite.
mounts_only_data_dir, for_presence_and_order, is_host_catalog, and
publishes_schema are not the key.
A missing one of those four still records the row as that surface's
value.
One that is not a bool is history_rewrite.
names_interpreter, falls_back_unsandboxed, reaches_by_socket,
copies_grants, copies_files, copies_credentials, accepted_as_execute,
grants_action, freezes_wider_rules, starts_process, joins, installs,
holds_sol, writes_balance, routes_sol, and stored stay off the row.
The check returns each of those false on an accepted reading.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object
semantics, or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not start a process, does not install, does not join, and does
not freeze the wider rules.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_light_client_packaging import (
    ObservationError,
    check_light_client_packaging,
)

_TABLE = "live_light_client_packaging"
_KIND = "light_client_packaging"
_SURFACES = frozenset(
    {"runtime", "process", "reach", "dependency", "catalog", "schema"}
)
_TEXT = (
    "runtime",
    "artifact",
    "pipe",
    "network_access",
    "host_action",
    "dependency_id",
    "catalog",
)
_KEY_BOOLS = (
    "inside_bubblewrap",
    "bwrap_missing",
    "namespace_failed",
)
_OFF = (
    "names_interpreter",
    "falls_back_unsandboxed",
    "reaches_by_socket",
    "copies_grants",
    "copies_files",
    "copies_credentials",
    "accepted_as_execute",
    "grants_action",
    "freezes_wider_rules",
    "starts_process",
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
CREATE TABLE IF NOT EXISTS live_light_client_packaging (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    surface TEXT NOT NULL,
    runtime TEXT NOT NULL,
    artifact TEXT NOT NULL,
    pipe TEXT NOT NULL,
    inside_bubblewrap INTEGER NOT NULL,
    bwrap_missing INTEGER NOT NULL,
    namespace_failed INTEGER NOT NULL,
    network_access TEXT NOT NULL,
    host_action TEXT NOT NULL,
    mounts_only_data_dir INTEGER NOT NULL,
    dependency_id TEXT NOT NULL,
    for_presence_and_order INTEGER NOT NULL,
    catalog TEXT NOT NULL,
    is_host_catalog INTEGER NOT NULL,
    publishes_schema INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (
        plugin_id,
        surface,
        runtime,
        artifact,
        pipe,
        inside_bubblewrap,
        bwrap_missing,
        namespace_failed,
        network_access,
        host_action,
        dependency_id,
        catalog
    )
)
"""

_INSERT = """
INSERT INTO live_light_client_packaging (
    kind,
    plugin_id,
    surface,
    runtime,
    artifact,
    pipe,
    inside_bubblewrap,
    bwrap_missing,
    namespace_failed,
    network_access,
    host_action,
    mounts_only_data_dir,
    dependency_id,
    for_presence_and_order,
    catalog,
    is_host_catalog,
    publishes_schema,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    surface,
    runtime,
    artifact,
    pipe,
    inside_bubblewrap,
    bwrap_missing,
    namespace_failed,
    network_access,
    host_action,
    mounts_only_data_dir,
    dependency_id,
    for_presence_and_order,
    catalog,
    is_host_catalog,
    publishes_schema,
    accepted,
    readable
FROM live_light_client_packaging
WHERE plugin_id = ?
  AND surface = ?
  AND runtime = ?
  AND artifact = ?
  AND pipe = ?
  AND inside_bubblewrap = ?
  AND bwrap_missing = ?
  AND namespace_failed = ?
  AND network_access = ?
  AND host_action = ?
  AND dependency_id = ?
  AND catalog = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_light_client_packaging table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_light_client_packaging_no_update",
        """
        CREATE TRIGGER live_light_client_packaging_no_update
        BEFORE UPDATE ON live_light_client_packaging
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_light_client_packaging_no_delete",
        """
        CREATE TRIGGER live_light_client_packaging_no_delete
        BEFORE DELETE ON live_light_client_packaging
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


def _plugin(accepted: dict[str, object]) -> str:
    if "plugin_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["plugin_id"]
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


def _text(accepted: dict[str, object], name: str) -> str:
    if name not in accepted or accepted[name] is None:
        return ""
    value = accepted[name]
    if type(value) is not str:
        raise ObservationError("history_rewrite")
    return value


def _key_bool(accepted: dict[str, object], name: str) -> int:
    if name not in accepted or type(accepted[name]) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if accepted[name] is True else 0


def _surface_flag(surface: str, name: str) -> bool:
    if name == "mounts_only_data_dir":
        return surface == "reach"
    if name == "for_presence_and_order":
        return surface == "dependency"
    if name == "is_host_catalog":
        return False
    return surface == "schema"


def _surface_bool(accepted: dict[str, object], name: str, expected: bool) -> int:
    if name not in accepted:
        return 1 if expected else 0
    value = accepted[name]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _packaging_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    plugin_id = _plugin(accepted)
    surface = _surface(accepted)
    texts = tuple(_text(accepted, name) for name in _TEXT)
    flags = tuple(_key_bool(accepted, name) for name in _KEY_BOOLS)
    mounts = _surface_bool(
        accepted,
        "mounts_only_data_dir",
        _surface_flag(surface, "mounts_only_data_dir"),
    )
    presence = _surface_bool(
        accepted,
        "for_presence_and_order",
        _surface_flag(surface, "for_presence_and_order"),
    )
    host_catalog = _surface_bool(
        accepted,
        "is_host_catalog",
        _surface_flag(surface, "is_host_catalog"),
    )
    publishes = _surface_bool(
        accepted,
        "publishes_schema",
        _surface_flag(surface, "publishes_schema"),
    )
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    runtime, artifact, pipe, network, host_action, dependency_id, catalog = texts
    inside, missing, failed = flags
    return (
        kind,
        plugin_id,
        surface,
        runtime,
        artifact,
        pipe,
        inside,
        missing,
        failed,
        network,
        host_action,
        mounts,
        dependency_id,
        presence,
        catalog,
        host_catalog,
        publishes,
        1,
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
        (
            key[1],
            key[2],
            key[3],
            key[4],
            key[5],
            key[6],
            key[7],
            key[8],
            key[9],
            key[10],
            key[12],
            key[14],
        ),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_light_client_packaging(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    surface: object,
    runtime: object = None,
    artifact: object = None,
    pipe: object = None,
    network_access: object = None,
    host_action: object = None,
    dependency_id: object = None,
    catalog: object = None,
    names_interpreter: object = False,
    inside_bubblewrap: object = False,
    bwrap_missing: object = False,
    namespace_failed: object = False,
    falls_back_unsandboxed: object = False,
    reaches_by_socket: object = False,
    mounts_only_data_dir: object = False,
    for_presence_and_order: object = False,
    copies_grants: object = False,
    copies_files: object = False,
    copies_credentials: object = False,
    accepted_as_execute: object = False,
    publishes_schema: object = False,
    grants_action: object = False,
    freezes_wider_rules: object = False,
    starts_process: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted packaging reading. The same twelve do not write again."""
    accepted = check_light_client_packaging(
        plugin_id=plugin_id,
        surface=surface,
        runtime=runtime,
        artifact=artifact,
        pipe=pipe,
        network_access=network_access,
        host_action=host_action,
        dependency_id=dependency_id,
        catalog=catalog,
        names_interpreter=names_interpreter,
        inside_bubblewrap=inside_bubblewrap,
        bwrap_missing=bwrap_missing,
        namespace_failed=namespace_failed,
        falls_back_unsandboxed=falls_back_unsandboxed,
        reaches_by_socket=reaches_by_socket,
        mounts_only_data_dir=mounts_only_data_dir,
        for_presence_and_order=for_presence_and_order,
        copies_grants=copies_grants,
        copies_files=copies_files,
        copies_credentials=copies_credentials,
        accepted_as_execute=accepted_as_execute,
        publishes_schema=publishes_schema,
        grants_action=grants_action,
        freezes_wider_rules=freezes_wider_rules,
        starts_process=starts_process,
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
    for name in ("stored", "readable"):
        if name in accepted and type(accepted[name]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _packaging_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
