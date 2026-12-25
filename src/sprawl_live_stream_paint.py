"""Store one live stream paint after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A paint row is written only after check_stream_paint accepts it.
This module does not copy those rules.
The check returns kind stream_paint, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream guess row.
The table is live_stream_paint.
This is not live_stream_guess.
This store does not call that store.
This store does not call the fan-out store.
The guess row is not replaced.
Section 1 still holds for paint.
Pixels, a skeleton, and a camera are not on the node.
The MatrixGame renderer, the skeleton, and the camera stay unbuilt plugins
on top of the stream.
A mesh stays off the wire.
A HUD stays outside the model.
The check does not paint.
This store does not paint and it does not join.
node_id and plugin_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
paint stays on the row and is the key.
The only plain strings are matrix_game, skeleton, and camera.
A missing paint is history_rewrite.
An empty paint is history_rewrite.
A paint whose type is not str is history_rewrite.
A string subclass of that paint is history_rewrite.
A paint outside those three is history_rewrite.
The same plugin with another of those three names is another row.
on_top stays on the row as true and is not the key.
A missing on_top still records as true.
False on_top, or an on_top that is not a bool, is history_rewrite.
built stays on the row as false and is not the key.
A missing built still records as false.
True built, or a built that is not a bool, is history_rewrite.
produces stays on the row as false and is not the key.
A missing produces still records as false.
True produces, or a produces that is not a bool, is history_rewrite.
pixels_on_node stays on the row as false and is not the key.
A missing pixels_on_node still records as false.
True pixels_on_node, or a pixels_on_node that is not a bool, is history_rewrite.
mesh_on_wire stays on the row as false and is not the key.
A missing mesh_on_wire still records as false.
True mesh_on_wire, or a mesh_on_wire that is not a bool, is history_rewrite.
hud_in_model stays on the row as false and is not the key.
A missing hud_in_model still records as false.
True hud_in_model, or a hud_in_model that is not a bool, is history_rewrite.
A different on_top, built, produces, pixels_on_node, mesh_on_wire, or
hud_in_model for the same three is history_rewrite.
joins stays off the row.
A missing joins still records.
True joins, or a joins that is not false, is history_rewrite.
A pixels_on_node, mesh_on_wire, or hud_in_model input that is not a bool
still records when the check accepts it, and that bit on the return stays
false.
A non-bool joins that the check accepts still records, and joins stays false
on the return.
Uniqueness is node_id, plugin_id, and paint.
The same three do not write again.
Paint that is not on top is refused.
A built plugin is refused.
A plugin that produces the stream is refused.
Pixels on the node are refused.
A mesh on the wire is refused.
A HUD inside the model is refused.
A missing kind still records as stream_paint.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not paint.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_stream_paint import ObservationError, check_stream_paint

_TABLE = "live_stream_paint"
_KIND = "stream_paint"
_PAINTS = ("matrix_game", "skeleton", "camera")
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

_CREATE = """
CREATE TABLE IF NOT EXISTS live_stream_paint (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    paint TEXT NOT NULL,
    on_top INTEGER NOT NULL,
    built INTEGER NOT NULL,
    produces INTEGER NOT NULL,
    pixels_on_node INTEGER NOT NULL,
    mesh_on_wire INTEGER NOT NULL,
    hud_in_model INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_paint (
    kind,
    node_id,
    plugin_id,
    paint,
    on_top,
    built,
    produces,
    pixels_on_node,
    mesh_on_wire,
    hud_in_model,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    plugin_id,
    paint,
    on_top,
    built,
    produces,
    pixels_on_node,
    mesh_on_wire,
    hud_in_model,
    accepted,
    readable
FROM live_stream_paint
WHERE node_id = ?
  AND plugin_id = ?
  AND paint = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_paint table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_paint_no_update",
        """
        CREATE TRIGGER live_stream_paint_no_update
        BEFORE UPDATE ON live_stream_paint
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_paint_no_delete",
        """
        CREATE TRIGGER live_stream_paint_no_delete
        BEFORE DELETE ON live_stream_paint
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


def _false_bit(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        return 0
    value = accepted[field]
    if type(value) is not bool or value is not False:
        raise ObservationError("history_rewrite")
    return 0


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _paint_name(accepted: dict[str, object]) -> str:
    if "paint" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["paint"]
    if type(value) is not str or value not in _PAINTS:
        raise ObservationError("history_rewrite")
    return value


def _paint_key(accepted: dict[str, object]) -> tuple[object, ...]:
    return (
        _row_kind(accepted),
        _plain(accepted, "node_id"),
        _plain(accepted, "plugin_id"),
        _paint_name(accepted),
        _bit(accepted, "on_top"),
        _false_bit(accepted, "built"),
        _false_bit(accepted, "produces"),
        _false_bit(accepted, "pixels_on_node"),
        _false_bit(accepted, "mesh_on_wire"),
        _false_bit(accepted, "hud_in_model"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:4]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_paint(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    plugin_id: object,
    paint: object,
    on_top: object,
    built: object = False,
    pixels_on_node: object = False,
    mesh_on_wire: object = False,
    hud_in_model: object = False,
    produces: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted paint. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_paint(
        node_id=node_id,
        plugin_id=plugin_id,
        paint=paint,
        on_top=on_top,
        built=built,
        pixels_on_node=pixels_on_node,
        mesh_on_wire=mesh_on_wire,
        hud_in_model=hud_in_model,
        produces=produces,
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
    key = _paint_key(accepted)
    found = _fetch(conn, key)
    if found is not None:
        if _same(found, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
