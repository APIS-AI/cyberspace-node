"""Store one live stream view after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A view is written only after check_stream_view accepts it.
This module does not copy those rules.
The check returns kind stream_view, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream wall row.
The table is live_stream_view.
This is not live_stream_wall.
This store does not call that store.
This store does not call the reader store.
The wall row is not replaced.
A graphics plugin only reads the stream that leaves the node and draws.
The client scaffold and the neural viewport are that kind of plugin, and both
stay unbuilt.
The identity server, the registry, and KLAW do not sit on the path.
Pixels stay off the node.
The check does not draw and it does not join.
This store does not draw and it does not join.
node_id and plugin_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
view stays on the row and is the key.
It is scaffold or neural_viewport.
A missing view is history_rewrite.
An empty view is history_rewrite.
A view whose type is not str is history_rewrite.
A string subclass of that view is history_rewrite.
A view outside those two is history_rewrite.
Scaffold and neural viewport are different rows.
reads stays on the row as true and is not the key.
A missing reads still records as true.
False reads, or a reads that is not a bool, is history_rewrite.
draws stays on the row as true and is not the key.
A missing draws still records as true.
False draws, or a draws that is not a bool, is history_rewrite.
built stays on the row as false and is not the key.
A missing built still records as false.
True built, or a built that is not a bool, is history_rewrite.
produces stays on the row as false and is not the key.
A missing produces still records as false.
True produces, or a produces that is not a bool, is history_rewrite.
on_path stays on the row as none and is not the key.
A missing on_path still records as none.
An on_path whose type is not str is history_rewrite.
A string subclass of that on_path is history_rewrite.
An on_path that is not none is history_rewrite.
A string subclass of on_path that the check accepts still records as none.
pixels_on_node stays on the row as false and is not the key.
A missing pixels_on_node still records as false.
True pixels_on_node, or a pixels_on_node that is not a bool, is
history_rewrite.
A pixels_on_node that is not a bool and is not true still records, and
pixels_on_node stays false on the return.
A different reads, draws, built, produces, on_path, or pixels_on_node for the
same three is history_rewrite.
Uniqueness is node_id, plugin_id, and view.
The same three do not write again.
A missing kind still records as stream_view.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false
on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not draw.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_stream_view import ObservationError, check_stream_view

_TABLE = "live_stream_view"
_KIND = "stream_view"
_VIEWS = ("scaffold", "neural_viewport")
_PATH = "none"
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
CREATE TABLE IF NOT EXISTS live_stream_view (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    view TEXT NOT NULL,
    reads INTEGER NOT NULL,
    draws INTEGER NOT NULL,
    built INTEGER NOT NULL,
    produces INTEGER NOT NULL,
    on_path TEXT NOT NULL,
    pixels_on_node INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_view (
    kind,
    node_id,
    plugin_id,
    view,
    reads,
    draws,
    built,
    produces,
    on_path,
    pixels_on_node,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    plugin_id,
    view,
    reads,
    draws,
    built,
    produces,
    on_path,
    pixels_on_node,
    accepted,
    readable
FROM live_stream_view
WHERE node_id = ?
  AND plugin_id = ?
  AND view = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_view table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_view_no_update",
        """
        CREATE TRIGGER live_stream_view_no_update
        BEFORE UPDATE ON live_stream_view
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_view_no_delete",
        """
        CREATE TRIGGER live_stream_view_no_delete
        BEFORE DELETE ON live_stream_view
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


def _view(accepted: dict[str, object]) -> str:
    if "view" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["view"]
    if type(value) is not str or value not in _VIEWS:
        raise ObservationError("history_rewrite")
    return value


def _path(accepted: dict[str, object]) -> str:
    if "on_path" not in accepted:
        return _PATH
    value = accepted["on_path"]
    if type(value) is not str or value != _PATH:
        raise ObservationError("history_rewrite")
    return _PATH


def _view_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    plugin_id = _plain(accepted, "plugin_id")
    view = _view(accepted)
    return (
        kind,
        node_id,
        plugin_id,
        view,
        _bit(accepted, "reads"),
        _bit(accepted, "draws"),
        _false_bit(accepted, "built"),
        _false_bit(accepted, "produces"),
        _path(accepted),
        _false_bit(accepted, "pixels_on_node"),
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


def store_stream_view(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    plugin_id: object,
    view: object,
    reads: object,
    draws: object,
    built: object = False,
    produces: object = False,
    on_path: object = "none",
    joins: object = False,
    pixels_on_node: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted view. The same three do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_view(
        node_id=node_id,
        plugin_id=plugin_id,
        view=view,
        reads=reads,
        draws=draws,
        built=built,
        produces=produces,
        on_path=on_path,
        joins=joins,
        pixels_on_node=pixels_on_node,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _view_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
