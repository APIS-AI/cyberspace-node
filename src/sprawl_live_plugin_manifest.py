"""Store one live plugin manifest after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin manifest is written only after check_plugin_manifest accepts it.
This module does not copy those rules.
The check returns kind plugin_manifest, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin promotion row.
A missing kind still records the row.
A plain kind of plugin_manifest is the same row.
A kind that is not plugin_manifest is history_rewrite.
A kind that is a string subclass is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool is history_rewrite.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write before that rule.
The check has no node id and no user id.
This store does not add either one.
Section 10 is one plugin's manifest.
A meeting on a surface stays in sprawl_plugin_intercom.py.
This store does not call that module.
The minimum fields are plugin_id, plugin_type, display_name,
creator_display_name, version, required, and declared permissions,
features, and metadata.
required is the bool the check returned.
permissions_declared, features_declared, and metadata_declared are true
on every row.
A dependency kind is none, required, or optional.
none has no dependency id and no surface.
A required dependency names another plugin and one surface, and presence
is true.
An optional dependency names another plugin and one surface, and presence
is false.
The surfaces are objects, channels, messages, manifests, and controls.
The host resolves a dependency.
The dependent uses the same pipes.
A dependency is not privileged, does not read private files, does not
import private internals, is not a side channel, and is not a trust
exemption.
Object actions declare a control schema, action ids, a parameter schema,
and availability defaults.
UI hints are the bool the check returned when actions are exposed, and
false when they are not.
Publishing that schema does not grant the action.
The check does not install, does not resolve, and does not grant.
The row records kind, plugin_id, plugin_type, display_name,
creator_display_name, version, required, permissions_declared,
features_declared, metadata_declared, dependency_kind, dependency_id,
surface, dependency_declared, host_resolves, presence, ordering,
same_pipes, exposes_actions, control_schema, action_ids,
parameter_schema, availability_defaults, ui_hints, privileged,
reads_private, imports_private, side_channel, and trust_exemption,
plus the accepted bit and that the row is readable.
The bools are integers.
dependency_id and surface are text or NULL.
NULL is the check's None.
privileged, reads_private, imports_private, side_channel, and
trust_exemption are false on every row.
Uniqueness is plugin_id.
The same plugin id does not write again.
Another plugin id is another row.
plugin_id is never NULL.
The other fields stay on the row and are not the key.
A different one of those for the same plugin id is history_rewrite and
leaves the row.
A missing plugin id, an empty plugin id, or a plugin id whose type is not
str is history_rewrite.
A missing plugin type, display name, creator display name, or version is
history_rewrite.
An empty one, or one whose type is not str, is history_rewrite.
A string subclass of one of them is history_rewrite.
required missing is history_rewrite.
It is the bool the check returned, stored as 0 or 1.
A value that is not a bool is history_rewrite.
permissions_declared, features_declared, or metadata_declared missing
records as true.
False, or a value that is not a bool, is history_rewrite.
A missing dependency kind is history_rewrite.
A kind that is not the plain string none, required, or optional is
history_rewrite.
A string subclass of a dependency kind is history_rewrite.
A none dependency records dependency_id NULL and surface NULL.
dependency_declared, host_resolves, presence, ordering, and same_pipes
record as false.
A returned dependency id or surface that is not NULL is history_rewrite.
An empty string is not NULL and is history_rewrite.
True, or a value that is not a bool, on one of those five is
history_rewrite.
A missing false one records as false.
A required or optional dependency has a plain dependency id that is not
the plugin id, and a plain surface that is one of the five.
A missing id, an empty id, a string subclass, or an id equal to the plugin
id is history_rewrite.
A missing surface, an empty surface, a string subclass, or a surface
outside the five is history_rewrite.
dependency_declared, host_resolves, ordering, and same_pipes are true.
A missing true one records as true.
False, or a value that is not a bool, is history_rewrite.
presence is true on a required dependency and false on an optional
dependency.
A missing presence records as that bool.
A value that is not that bool is history_rewrite.
exposes_actions missing is history_rewrite.
It is the bool the check returned, stored as 0 or 1.
A value that is not a bool is history_rewrite.
When it is true, control_schema, action_ids, parameter_schema, and
availability_defaults are true.
A missing true one records as true.
False, or a value that is not a bool, is history_rewrite.
ui_hints is the bool the check returned.
Missing ui_hints on an exposed reading is history_rewrite.
A value that is not a bool is history_rewrite.
When exposes_actions is false, those four and ui_hints are false.
A missing false one records as false.
True, or a value that is not a bool, is history_rewrite.
privileged, reads_private, imports_private, side_channel, or
trust_exemption missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: dependency_kind none, dependency_id
None, surface None, and the false flags for the dependency, the private
path, the actions, resolves, grants, joins, and installs.
plugin_id, plugin_type, display_name, creator_display_name, version,
required, permissions_declared, features_declared, and metadata_declared
have no defaults.
The store passes them through.
resolves, grants, joins, installs, holds_sol, writes_balance, routes_sol,
and stored stay off the row.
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
It does not install, does not resolve, does not grant, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_manifest import (
    ObservationError,
    check_plugin_manifest,
)

_TABLE = "live_plugin_manifest"
_KIND = "plugin_manifest"
_DEPENDENCIES = frozenset({"none", "required", "optional"})
_SURFACES = frozenset({"objects", "channels", "messages", "manifests", "controls"})
_DECLARED = (
    "permissions_declared",
    "features_declared",
    "metadata_declared",
)
_CLOSED = (
    "privileged",
    "reads_private",
    "imports_private",
    "side_channel",
    "trust_exemption",
)
_OFF = (
    "resolves",
    "grants",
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
_ACTION_TRUE = (
    "control_schema",
    "action_ids",
    "parameter_schema",
    "availability_defaults",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_manifest (
    kind TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    plugin_type TEXT NOT NULL,
    display_name TEXT NOT NULL,
    creator_display_name TEXT NOT NULL,
    version TEXT NOT NULL,
    required INTEGER NOT NULL,
    permissions_declared INTEGER NOT NULL,
    features_declared INTEGER NOT NULL,
    metadata_declared INTEGER NOT NULL,
    dependency_kind TEXT NOT NULL,
    dependency_id TEXT,
    surface TEXT,
    dependency_declared INTEGER NOT NULL,
    host_resolves INTEGER NOT NULL,
    presence INTEGER NOT NULL,
    ordering INTEGER NOT NULL,
    same_pipes INTEGER NOT NULL,
    exposes_actions INTEGER NOT NULL,
    control_schema INTEGER NOT NULL,
    action_ids INTEGER NOT NULL,
    parameter_schema INTEGER NOT NULL,
    availability_defaults INTEGER NOT NULL,
    ui_hints INTEGER NOT NULL,
    privileged INTEGER NOT NULL,
    reads_private INTEGER NOT NULL,
    imports_private INTEGER NOT NULL,
    side_channel INTEGER NOT NULL,
    trust_exemption INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (plugin_id)
)
"""

_INSERT = """
INSERT INTO live_plugin_manifest (
    kind,
    plugin_id,
    plugin_type,
    display_name,
    creator_display_name,
    version,
    required,
    permissions_declared,
    features_declared,
    metadata_declared,
    dependency_kind,
    dependency_id,
    surface,
    dependency_declared,
    host_resolves,
    presence,
    ordering,
    same_pipes,
    exposes_actions,
    control_schema,
    action_ids,
    parameter_schema,
    availability_defaults,
    ui_hints,
    privileged,
    reads_private,
    imports_private,
    side_channel,
    trust_exemption,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    plugin_id,
    plugin_type,
    display_name,
    creator_display_name,
    version,
    required,
    permissions_declared,
    features_declared,
    metadata_declared,
    dependency_kind,
    dependency_id,
    surface,
    dependency_declared,
    host_resolves,
    presence,
    ordering,
    same_pipes,
    exposes_actions,
    control_schema,
    action_ids,
    parameter_schema,
    availability_defaults,
    ui_hints,
    privileged,
    reads_private,
    imports_private,
    side_channel,
    trust_exemption,
    accepted,
    readable
FROM live_plugin_manifest
WHERE plugin_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_manifest table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_manifest_no_update",
        """
        CREATE TRIGGER live_plugin_manifest_no_update
        BEFORE UPDATE ON live_plugin_manifest
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_manifest_no_delete",
        """
        CREATE TRIGGER live_plugin_manifest_no_delete
        BEFORE DELETE ON live_plugin_manifest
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


def _text(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _present_bool(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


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


def _dependency_kind(accepted: dict[str, object]) -> str:
    if "dependency_kind" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["dependency_kind"]
    if type(value) is not str or value not in _DEPENDENCIES:
        raise ObservationError("history_rewrite")
    return value


def _absent(accepted: dict[str, object], field: str) -> None:
    if field not in accepted or accepted[field] is None:
        return None
    raise ObservationError("history_rewrite")


def _peer(accepted: dict[str, object], plugin_id: str) -> str:
    if "dependency_id" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["dependency_id"]
    if type(value) is not str or value == "" or value == plugin_id:
        raise ObservationError("history_rewrite")
    return value


def _surface(accepted: dict[str, object]) -> str:
    if "surface" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["surface"]
    if type(value) is not str or value not in _SURFACES:
        raise ObservationError("history_rewrite")
    return value


def _dependency_fields(
    accepted: dict[str, object],
    plugin_id: str,
    kind_name: str,
) -> tuple[object, ...]:
    if kind_name == "none":
        return (
            _absent(accepted, "dependency_id"),
            _absent(accepted, "surface"),
            _false_bit(accepted, "dependency_declared"),
            _false_bit(accepted, "host_resolves"),
            _false_bit(accepted, "presence"),
            _false_bit(accepted, "ordering"),
            _false_bit(accepted, "same_pipes"),
        )
    presence = (
        _true_bit(accepted, "presence")
        if kind_name == "required"
        else _false_bit(accepted, "presence")
    )
    return (
        _peer(accepted, plugin_id),
        _surface(accepted),
        _true_bit(accepted, "dependency_declared"),
        _true_bit(accepted, "host_resolves"),
        presence,
        _true_bit(accepted, "ordering"),
        _true_bit(accepted, "same_pipes"),
    )


def _action_fields(accepted: dict[str, object], exposes: int) -> tuple[int, ...]:
    if exposes:
        return (
            _true_bit(accepted, "control_schema"),
            _true_bit(accepted, "action_ids"),
            _true_bit(accepted, "parameter_schema"),
            _true_bit(accepted, "availability_defaults"),
            _present_bool(accepted, "ui_hints"),
        )
    return (
        _false_bit(accepted, "control_schema"),
        _false_bit(accepted, "action_ids"),
        _false_bit(accepted, "parameter_schema"),
        _false_bit(accepted, "availability_defaults"),
        _false_bit(accepted, "ui_hints"),
    )


def _manifest_key(accepted: dict[str, object]) -> tuple[object, ...]:
    plugin_id = _text(accepted, "plugin_id")
    kind_name = _dependency_kind(accepted)
    exposes = _present_bool(accepted, "exposes_actions")
    return (
        _row_kind(accepted),
        plugin_id,
        _text(accepted, "plugin_type"),
        _text(accepted, "display_name"),
        _text(accepted, "creator_display_name"),
        _text(accepted, "version"),
        _present_bool(accepted, "required"),
        *tuple(_true_bit(accepted, field) for field in _DECLARED),
        kind_name,
        *_dependency_fields(accepted, plugin_id, kind_name),
        exposes,
        *_action_fields(accepted, exposes),
        *tuple(_false_bit(accepted, field) for field in _CLOSED),
        _accepted_bit(accepted),
        _true_bit(accepted, "readable"),
    )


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


def store_plugin_manifest(
    conn: sqlite3.Connection,
    *,
    plugin_id: object,
    plugin_type: object,
    display_name: object,
    creator_display_name: object,
    version: object,
    required: object,
    permissions_declared: object,
    features_declared: object,
    metadata_declared: object,
    dependency_kind: object = "none",
    dependency_id: object = None,
    surface: object = None,
    dependency_declared: object = False,
    host_resolves: object = False,
    presence: object = False,
    ordering: object = False,
    privileged: object = False,
    reads_private: object = False,
    imports_private: object = False,
    side_channel: object = False,
    trust_exemption: object = False,
    same_pipes: object = False,
    exposes_actions: object = False,
    control_schema: object = False,
    action_ids: object = False,
    parameter_schema: object = False,
    availability_defaults: object = False,
    ui_hints: object = False,
    resolves: object = False,
    grants: object = False,
    joins: object = False,
    installs: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same plugin id does not write again."""
    accepted = check_plugin_manifest(
        plugin_id=plugin_id,
        plugin_type=plugin_type,
        display_name=display_name,
        creator_display_name=creator_display_name,
        version=version,
        required=required,
        permissions_declared=permissions_declared,
        features_declared=features_declared,
        metadata_declared=metadata_declared,
        dependency_kind=dependency_kind,
        dependency_id=dependency_id,
        surface=surface,
        dependency_declared=dependency_declared,
        host_resolves=host_resolves,
        presence=presence,
        ordering=ordering,
        privileged=privileged,
        reads_private=reads_private,
        imports_private=imports_private,
        side_channel=side_channel,
        trust_exemption=trust_exemption,
        same_pipes=same_pipes,
        exposes_actions=exposes_actions,
        control_schema=control_schema,
        action_ids=action_ids,
        parameter_schema=parameter_schema,
        availability_defaults=availability_defaults,
        ui_hints=ui_hints,
        resolves=resolves,
        grants=grants,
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
    key = _manifest_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
