"""Store one live skeleton portal crossing after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A crossing is written only after check_skeleton_portal accepts it.
This module does not copy those rules.
The check returns the crossing, the portal id, and the accepted bit, so those
stay on the row.
The check does not return a kind, a portal pair, a source room, a
destination, an anchor, a shape, an activation, an access mode, a status,
a boundary bit, a both-ends bit, a destination-open bit, a readable bit,
or a stored bit.
The row records the kind, the crossing, the portal id, the accepted bit,
and that the row is readable.
The kind is skeleton_portal.
The accepted bit is true.
Sections 9.2, 9.3, and 9.5 are the portal fields, the crossing rule, and
the pair rule.
A crossing is passable_boundary or portal.
Adjacency is not traversability.
A passable boundary is allowed when that boundary is passable.
A portal is allowed when both ends are placed, the status is placed, the
activation is active, the access is open, and the destination is open.
The pair, the rooms, the anchors, the shape, the activation, the access,
the status, the boundary bit, the both-ends bit, and the destination-open
bit stay off the row.
A balance stays off the row.
A SOL hold, a written balance, a routed balance, and a portal fee stay off
the row.
Uniqueness is the crossing and the portal id.
The same crossing and portal do not write again.
A different pair, room, anchor, shape, activation, access, status, boundary
bit, both-ends bit, or destination-open bit does not write again.
Those values are not the row.
A different crossing is another row.
A different portal is another row.
A crossing of only spaces is not a row.
A case-different crossing is not a row.
An empty crossing is not a row.
A portal id of only spaces is a row when the check accepts it.
An empty portal id is not a row.
A different accepted bit for that crossing is history_rewrite and leaves
the row.
A different readable bit for that crossing is history_rewrite and leaves
the row.
A kind that is not skeleton portal returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton portal returns without a
write.
A kind that is a string subclass of skeleton portal is history_rewrite.
A returned crossing that is missing, not a string, empty, a string
subclass, or not one of the two is history_rewrite.
A string subclass is not a string.
A string subclass of a text field is field_missing.
The check refuses it.
It is not a row.
The check does not return a string subclass.
A returned portal id that is missing, not a string, empty, or a string
subclass is history_rewrite.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a portal pair, a source room, a destination, an
anchor, a shape, an activation, an access mode, a status, a boundary bit,
a both-ends bit, a destination-open bit, a balance, a SOL hold, an
internal economy, plugin object semantics, or a fee is history_rewrite
when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a bool field the check does not read still records
the row when the crossing and the portal id are plain strings.
The subclass does not stay on the row.
An empty text field is field_missing.
A string subclass of a text field is field_missing.
A text field that is not a string is field_missing.
An activation that is not active or inactive is field_unknown.
An access mode that is not open or denied is field_unknown.
A status that is not placed or incomplete is field_unknown.
That refusal is checked before the crossing.
A crossing of adjacent is adjacency_not_traversal.
A passable boundary that is not exactly true is boundary_denied.
A portal whose ends are not both placed, or whose status is not placed,
is pair_incomplete.
That refusal is checked before the activation.
An inactive portal is portal_inactive.
A denied portal is portal_access_denied.
A destination that is not exactly open is destination_blocked.
Any other crossing is crossing_unknown.
A crossing of only spaces is crossing_unknown.
A case-different crossing is crossing_unknown.
The check uses identity with True on the bit it reads.
It does not require a bool on a bit it does not read.
A non-bool the check accepts is the same row and stays off it.
A non-bool the check refuses writes nothing.
The store does not add a bool rule.
A missing field, an unknown field, adjacency, a denied boundary, an
incomplete pair, an inactive portal, a denied portal, a blocked
destination, and an unknown crossing write nothing.
A hold of SOL, a written balance, a routed balance, and a portal fee
write nothing when the result names them.
The check does not take those flags.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a crossing is valid.
It does not place a portal.
It does not store a pair, a room, an anchor, a shape, an activation, an
access mode, a status, or a boundary bit.
It does not store a private key.
It does not collect a portal fee.
The claim is readable.
The crossing is one section 9.3 crossing the check returned.
The portal id is the section 9.2 portal id the check returned.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_portal import (
    ObservationError,
    check_skeleton_portal,
)

_TABLE = "live_skeleton_portal"
_KIND = "skeleton_portal"
_CROSSINGS = frozenset({"passable_boundary", "portal"})
_CLOSED = (
    "portal_pair_id",
    "source_room_id",
    "destination_ref",
    "source_anchor",
    "destination_anchor",
    "shape_type",
    "shape_payload",
    "activation_state",
    "access_mode",
    "status",
    "boundary_passable",
    "both_ends_placed",
    "destination_open",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_portal (
    kind TEXT NOT NULL,
    crossing TEXT NOT NULL,
    portal_id TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (kind, crossing, portal_id)
)
"""

_INSERT = """
INSERT INTO live_skeleton_portal (
    kind, crossing, portal_id, accepted, readable
) VALUES (?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, crossing, portal_id, accepted, readable
FROM live_skeleton_portal
WHERE kind = ? AND crossing = ? AND portal_id = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_portal table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_skeleton_portal_no_update",
        """
        CREATE TRIGGER live_skeleton_portal_no_update
        BEFORE UPDATE ON live_skeleton_portal
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_portal_no_delete",
        """
        CREATE TRIGGER live_skeleton_portal_no_delete
        BEFORE DELETE ON live_skeleton_portal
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


def _portal_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    crossing = accepted.get("crossing")
    if type(crossing) is not str or crossing not in _CROSSINGS:
        raise ObservationError("history_rewrite")
    portal_id = accepted.get("portal_id")
    if type(portal_id) is not str or portal_id == "":
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    return (
        kind,
        crossing,
        portal_id,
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


def store_skeleton_portal(
    conn: sqlite3.Connection,
    *,
    portal_id: object,
    portal_pair_id: object,
    source_room_id: object,
    destination_ref: object,
    source_anchor: object,
    destination_anchor: object,
    shape_type: object,
    shape_payload: object,
    activation_state: object,
    access_mode: object,
    status: object,
    boundary_passable: object,
    both_ends_placed: object,
    destination_open: object,
    crossing: object,
) -> dict[str, object]:
    """Store one accepted crossing. The same crossing and portal do not write again."""
    accepted = check_skeleton_portal(
        portal_id=portal_id,
        portal_pair_id=portal_pair_id,
        source_room_id=source_room_id,
        destination_ref=destination_ref,
        source_anchor=source_anchor,
        destination_anchor=destination_anchor,
        shape_type=shape_type,
        shape_payload=shape_payload,
        activation_state=activation_state,
        access_mode=access_mode,
        status=status,
        boundary_passable=boundary_passable,
        both_ends_placed=both_ends_placed,
        destination_open=destination_open,
        crossing=crossing,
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
    key = _portal_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
