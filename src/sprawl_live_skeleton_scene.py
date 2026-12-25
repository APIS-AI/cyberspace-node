"""Store one live skeleton scene after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A scene is written only after check_skeleton_scene accepts it.
This module does not copy those rules.
The check returns the form and the accepted bit, so those stay on the row.
The check does not return a kind, a room bit, a participants bit, a portals
bit, an objects bit, an occupancy bit, a readable bit, or a stored bit.
The row records the kind, the form, the accepted bit, and that the row is
readable.
The kind is skeleton_scene.
The accepted bit is true.
Sections 10.1, 10.2, and 10.5 are the scene contents, the scene forms, and
the forms that are not a scene.
A form is counts, summary, changed_items, or transition.
A scene names a room, participants, portals, objects, and occupancy.
A raw dump, a render state, and plugin meaning are not forms.
The five presence bits stay off the row.
They are not the row.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
Uniqueness is the form.
The same form does not write again.
A different form is another row.
A form of only spaces is not a row.
A case-different form is not a row.
An empty form is not a row.
A different accepted bit for that form is history_rewrite and leaves the row.
A different readable bit for that form is history_rewrite and leaves the row.
A kind that is not skeleton scene returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton scene returns without a write.
A kind that is a string subclass of skeleton scene is history_rewrite.
A returned form that is missing, not a string, empty, a string subclass, or
not one of the four is history_rewrite.
A string subclass is not a string.
A string subclass of a form passes the check when the value matches and is
history_rewrite.
It is not a row.
The check can return a string subclass.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a presence bit, a balance, a SOL hold, an internal
economy, plugin object semantics, or a fee is history_rewrite when that
value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A presence bit that is not exactly true is scene_incomplete.
That refusal is checked before the form.
A string subclass of a presence bit is scene_incomplete.
A form of raw_dump, render_state, or plugin_meaning is that code.
A string subclass of one of those forms is that code.
Any other form is form_unknown.
A form of only spaces is form_unknown.
A case-different form is form_unknown.
An empty form is form_unknown.
A string subclass of an empty form is form_unknown.
A form that is not a string and is not a matching subclass is form_unknown.
The check uses identity with True on each presence bit.
It does not require a bool beyond that identity.
A non-bool the check refuses writes nothing.
The store does not add a bool rule.
An incomplete scene, a raw dump, a render state, plugin meaning, and an
unknown form write nothing.
A hold of SOL, a written balance, and a routed balance write nothing when
the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a scene is valid.
It does not read a scene store.
It does not store a presence bit.
It does not store a private key.
The claim is readable.
The form is one section 10.2 form the check returned.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_scene import (
    ObservationError,
    check_skeleton_scene,
)

_TABLE = "live_skeleton_scene"
_KIND = "skeleton_scene"
_FORMS = frozenset({"counts", "summary", "changed_items", "transition"})
_CLOSED = (
    "has_room",
    "has_participants",
    "has_portals",
    "has_objects",
    "has_occupancy",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_scene (
    kind TEXT NOT NULL,
    form TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, form)
)
"""

_INSERT = """
INSERT INTO live_skeleton_scene (
    kind, form, accepted, readable
) VALUES (?, ?, ?, ?)
"""

_READ = """
SELECT kind, form, accepted, readable
FROM live_skeleton_scene
WHERE kind = ? AND form = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_scene table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_scene_no_update",
        """
        CREATE TRIGGER live_skeleton_scene_no_update
        BEFORE UPDATE ON live_skeleton_scene
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_scene_no_delete",
        """
        CREATE TRIGGER live_skeleton_scene_no_delete
        BEFORE DELETE ON live_skeleton_scene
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


def _scene_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    form = accepted.get("form")
    if type(form) is not str or form not in _FORMS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        form,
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


def store_skeleton_scene(
    conn: sqlite3.Connection,
    *,
    has_room: object,
    has_participants: object,
    has_portals: object,
    has_objects: object,
    has_occupancy: object,
    form: object,
) -> dict[str, object]:
    """Store one accepted scene. The same form does not write again."""
    accepted = check_skeleton_scene(
        has_room=has_room,
        has_participants=has_participants,
        has_portals=has_portals,
        has_objects=has_objects,
        has_occupancy=has_occupancy,
        form=form,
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
    key = _scene_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
