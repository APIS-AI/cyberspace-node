"""Store one live skeleton plugin-boundary feature after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A feature is written only after check_skeleton_plugin_boundary accepts it.
This module does not copy those rules.
The check returns the feature, the layer, and the accepted bit, so those
stay on the row.
The check does not return a kind, a readable bit, or a stored bit.
The row records the kind, the feature, the layer, the accepted bit, and
that the row is readable.
The kind is skeleton_plugin_boundary.
The accepted bit is true.
Section 6 is the plugin boundary.
Section 14 names the follow-on plugin targets.
A plugin feature stays a plugin.
A core feature stays core.
Scaffold helpers, building tools, crafting, room automation, a pathing
assistant, room policy, scene annotation, building UX, game logic, a
visual theme, advanced physics, and a construction assistant are plugins.
Movement, room geometry, a portal, a scene envelope, and permission are
core.
Logic over movement, room geometry, scene state, and permissions stays a
plugin.
An internal economy is refused.
A balance is refused.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the feature.
The same feature does not write again.
Those values are not the row.
A different feature is another row.
A feature of only spaces is not a row.
A case-different feature is not a row.
An empty feature is not a row.
A different layer for that feature is history_rewrite and leaves the row.
A different accepted bit for that feature is history_rewrite and leaves
the row.
A different readable bit for that feature is history_rewrite and leaves
the row.
A kind that is not skeleton plugin boundary returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton plugin boundary returns
without a write.
A kind that is a string subclass of skeleton plugin boundary is
history_rewrite.
A returned feature that is missing, not a string, empty, a string
subclass, or not one of the known features is history_rewrite.
A string subclass is not a string.
A layer that is missing, not a string, empty, a string subclass, or not
the layer for that feature is history_rewrite.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, or an internal economy is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
An empty feature is feature_missing.
A feature that is not a string is feature_missing.
A string subclass is feature_missing.
The check refuses it.
It is not a row.
Logic over the substrate is stays_plugin.
An economy feature is economy_refused.
An unknown feature is feature_unknown.
A bad feature, a missing feature, logic over the substrate, an economy
feature, and an unknown feature write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a feature is a plugin or core.
It does not store a private key.
The claim is readable.
The feature is one section 6 or section 14 claim, or one core substrate
feature.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_plugin_boundary import (
    ObservationError,
    check_skeleton_plugin_boundary,
)

_TABLE = "live_skeleton_plugin_boundary"
_KIND = "skeleton_plugin_boundary"
_PLUGINS = frozenset(
    {
        "scaffold",
        "building_helper",
        "crafting",
        "room_automation",
        "pathing_assistant",
        "room_policy",
        "scene_annotation",
        "building_ux",
        "game_logic",
        "visual_theme",
        "advanced_physics",
        "construction_assistant",
    }
)
_CORE = frozenset(
    {
        "movement",
        "room_geometry",
        "portal",
        "scene_envelope",
        "permission",
    }
)
_KNOWN = _PLUGINS | _CORE
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "economy",
    "commerce_balance",
    "core_commerce_balance",
    "core_balance",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_plugin_boundary (
    kind TEXT NOT NULL,
    feature TEXT NOT NULL,
    layer TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, feature)
)
"""

_INSERT = """
INSERT INTO live_skeleton_plugin_boundary (
    kind, feature, layer, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, feature, layer, accepted, readable
FROM live_skeleton_plugin_boundary
WHERE kind = ? AND feature = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_plugin_boundary table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_plugin_boundary_no_update",
        """
        CREATE TRIGGER live_skeleton_plugin_boundary_no_update
        BEFORE UPDATE ON live_skeleton_plugin_boundary
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_plugin_boundary_no_delete",
        """
        CREATE TRIGGER live_skeleton_plugin_boundary_no_delete
        BEFORE DELETE ON live_skeleton_plugin_boundary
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
    for name in _CLOSED:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _layer_for(feature: str) -> str:
    if feature in _PLUGINS:
        return "plugin"
    return "core"


def _boundary_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    feature = accepted.get("feature")
    if type(feature) is not str or feature not in _KNOWN:
        raise ObservationError("history_rewrite")
    layer = accepted.get("layer")
    if type(layer) is not str or layer != _layer_for(feature):
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        feature,
        layer,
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
        (key[0], key[1]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_skeleton_plugin_boundary(
    conn: sqlite3.Connection,
    *,
    feature: object,
) -> dict[str, object]:
    """Store one feature. The same feature does not write again."""
    accepted = check_skeleton_plugin_boundary(feature=feature)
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
    key = _boundary_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
