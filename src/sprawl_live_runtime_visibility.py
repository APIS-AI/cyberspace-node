"""Store one live runtime visibility claim after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A claim is written only after check_runtime_visibility accepts it.
This module does not copy those rules.
The check returns the accepted bit, the viewer, the scope, and stored false.
stored false still records the row.
It is the check's own return, so the store does not treat it as
history_rewrite.
The row does not have a stored column.
The check does not return a kind, a readable bit, visible, or advertised.
Those stay off the row.
The row records the kind, the viewer, the scope, the accepted bit, and
that the row is readable.
The kind is runtime_visibility.
The accepted bit is true.
Section 3 moderation visibility and capability advertisement is the
runtime visibility claim.
Viewers the check knows are owner, moderator, participant, and anonymous.
Scopes are room and node.
Advertised values are permitted and gated.
Anonymous is anonymous_observation.
It is not a row.
A gated advertisement is not_advertised.
It is not a row.
An owner or a moderator who is not visible is moderator_hidden.
A participant at node scope is room_limited.
An unknown viewer is viewer_unknown.
An unknown scope is scope_unknown.
An unknown advertisement is advertised_unknown.
An empty viewer or a viewer that is not a string is viewer_missing.
An empty scope or a scope that is not a string is scope_missing.
An empty advertisement or an advertisement that is not a string is
advertised_missing.
A visible bit that is not exactly True and not exactly False is
dishonest_claim.
Accepted rows are owner with room, owner with node, moderator with room,
moderator with node, and participant with room.
Staff are visible.
The participant room accepts either visible bit.
A balance stays off the row.
A SOL hold, a written balance, and a routed balance stay off the row.
A fee stays off the row.
Uniqueness is the viewer and the scope.
Those five pairs are five rows.
The same pair does not write again.
A different visible bit for participant room is the same row.
A different accepted bit for that pair is history_rewrite and leaves the
row.
A different readable bit for that pair is history_rewrite and leaves the
row.
The check uses isinstance on the viewer, the scope, and the advertisement.
A string subclass is a string for the check.
An empty viewer, including a string subclass of an empty viewer, is
viewer_missing.
That refusal is checked before the scope.
A string subclass of an accepted viewer passes the check, and the returned
viewer is that subclass.
A returned viewer that is a string subclass is history_rewrite.
It is not a row.
The store does not add a stricter input rule.
A string subclass of anonymous is anonymous_observation.
A string subclass of gated is not_advertised.
A string subclass of an unknown viewer is viewer_unknown.
The order is viewer_missing, then scope_missing, then advertised_missing,
then dishonest_claim, then viewer_unknown, then scope_unknown, then
advertised_unknown, then anonymous_observation, then not_advertised, then
moderator_hidden, then room_limited.
A bad visible bit is dishonest_claim even when the viewer is unknown and
even when the viewer is anonymous.
Anonymous with a gated advertisement is anonymous_observation, not
not_advertised.
An owner who is hidden and gated is not_advertised, not moderator_hidden.
A participant at node scope with a gated advertisement is not_advertised,
not room_limited.
The check returns the viewer and the scope it was given and stored false.
A returned viewer that is missing, not a string, empty, a string subclass,
or not one of the four viewers is history_rewrite.
A returned scope that is missing, not a string, empty, a string subclass,
or not room or node is history_rewrite.
Participant with node is history_rewrite.
A returned anonymous is history_rewrite.
Anonymous is not a row.
A kind that is not runtime visibility returns without a write.
A missing kind still records the row.
A kind that is not a string and is not runtime visibility returns without
a write.
A kind that is a string subclass of another word returns without a write.
A kind that is a string subclass of runtime visibility is history_rewrite.
A plain kind of runtime visibility on the result is the same row.
An accepted bit that is missing, not a bool, or not true is
history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is false still records the row.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a balance, a SOL hold, a written balance, a routed
balance, an internal economy, plugin object semantics, or a fee is
history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a closed flag on the result is history_rewrite.
A missing viewer, a missing scope, a missing advertisement, a dishonest
claim, an unknown viewer, an unknown scope, an unknown advertisement,
anonymous observation, a gated advertisement, a hidden moderator, and a
participant at node scope write nothing.
A hold of SOL, a written balance, and a routed balance write nothing
when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not deliver a manifest.
It does not change who is visible.
It does not store a private key.
The claim is readable.
The pair is one section 3 visibility pair.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_runtime_visibility import (
    ObservationError,
    check_runtime_visibility,
)

_TABLE = "live_runtime_visibility"
_KIND = "runtime_visibility"
_VIEWERS = frozenset({"owner", "moderator", "participant", "anonymous"})
_SCOPES = frozenset({"room", "node"})
_PAIRS = frozenset({
    ("owner", "room"),
    ("owner", "node"),
    ("moderator", "room"),
    ("moderator", "node"),
    ("participant", "room"),
})
_CLOSED = (
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_runtime_visibility (
    kind TEXT NOT NULL,
    viewer TEXT NOT NULL,
    scope TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, viewer, scope)
)
"""

_INSERT = """
INSERT INTO live_runtime_visibility (
    kind, viewer, scope, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, viewer, scope, accepted, readable
FROM live_runtime_visibility
WHERE kind = ? AND viewer = ? AND scope = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_runtime_visibility table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_runtime_visibility_no_update",
        """
        CREATE TRIGGER live_runtime_visibility_no_update
        BEFORE UPDATE ON live_runtime_visibility
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_runtime_visibility_no_delete",
        """
        CREATE TRIGGER live_runtime_visibility_no_delete
        BEFORE DELETE ON live_runtime_visibility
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


def _visibility_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    viewer = accepted.get("viewer")
    if type(viewer) is not str or viewer not in _VIEWERS:
        raise ObservationError("history_rewrite")
    scope = accepted.get("scope")
    if type(scope) is not str or scope not in _SCOPES:
        raise ObservationError("history_rewrite")
    if (viewer, scope) not in _PAIRS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        viewer,
        scope,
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
        (key[0], key[1], key[2]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_runtime_visibility(
    conn: sqlite3.Connection,
    *,
    viewer: object,
    scope: object,
    visible: object,
    advertised: object,
) -> dict[str, object]:
    """Store one accepted pair. The same pair does not write again."""
    accepted = check_runtime_visibility(
        viewer=viewer,
        scope=scope,
        visible=visible,
        advertised=advertised,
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
    key = _visibility_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
