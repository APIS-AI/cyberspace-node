"""Store one live stream grant after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A grant is written only after check_stream_grant accepts it.
This module does not copy those rules.
The check returns kind stream_grant, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the stream sight row.
The table is live_stream_grant.
This is not live_stream_sight.
This store does not call that store.
This store does not call the delivery store.
The sight row is not replaced.
The node owner orders the plugins.
One grant covers the stream.
Revoking it stops the next pass.
A plugin may propose a speed only inside that grant.
The identity server, the registry, and KLAW do not issue it.
The check does not issue the grant.
This store does not issue the grant.
node_id, owner_id, and plugin_id stay on the row and are the key.
A missing one of those is history_rewrite.
An empty one of those is history_rewrite.
A string subclass of one of those is history_rewrite.
order stays on the row and is the key.
It is an int stored as an integer, not a packed bound.
Zero is a row.
A missing order is history_rewrite.
A bool is not an int.
A value whose type is not int is history_rewrite.
A negative order is history_rewrite.
A different order is another row.
next_pass stays on the row and is the key.
It may be true or false.
A missing next_pass is history_rewrite.
A next_pass whose type is not bool is history_rewrite.
True and false are different rows.
The table is append-only, so a revoke does not rewrite a live row.
proposes_speed stays on the row and is the key.
It may be true or false.
A missing proposes_speed is history_rewrite.
A proposes_speed whose type is not bool is history_rewrite.
True and false are different rows.
A speed proposal is another row from the same place with no proposal.
issued_by stays on the row as node and is not the key.
A missing issued_by still records as node.
An issued_by whose type is not str is history_rewrite.
A string subclass of that issued_by is history_rewrite.
An issued_by that is not node is history_rewrite.
A string subclass of issued_by that the check accepts still records as node.
A different issued_by for the same six is history_rewrite.
covers_stream stays on the row as true and is not the key.
A missing covers_stream still records as true.
False covers_stream, or a covers_stream that is not a bool, is
history_rewrite.
writes_position stays on the row as false and is not the key.
A missing writes_position still records as false.
True writes_position, or a writes_position that is not a bool, is
history_rewrite.
A different covers_stream or writes_position for the same six is
history_rewrite.
live and inside_grant stay off the row.
The check does not return them.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
Uniqueness is node_id, owner_id, plugin_id, order, next_pass, and
proposes_speed.
The same six do not write again.
A missing kind still records as stream_grant.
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
It does not issue the grant.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_stream_grant import ObservationError, check_stream_grant

_TABLE = "live_stream_grant"
_KIND = "stream_grant"
_ISSUED = "node"
_OFF_CARD = (
    "live",
    "inside_grant",
)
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
CREATE TABLE IF NOT EXISTS live_stream_grant (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    plugin_id TEXT NOT NULL,
    "order" INTEGER NOT NULL,
    next_pass INTEGER NOT NULL,
    proposes_speed INTEGER NOT NULL,
    issued_by TEXT NOT NULL,
    covers_stream INTEGER NOT NULL,
    writes_position INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_stream_grant (
    kind,
    node_id,
    owner_id,
    plugin_id,
    "order",
    next_pass,
    proposes_speed,
    issued_by,
    covers_stream,
    writes_position,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    owner_id,
    plugin_id,
    "order",
    next_pass,
    proposes_speed,
    issued_by,
    covers_stream,
    writes_position,
    accepted,
    readable
FROM live_stream_grant
WHERE node_id = ?
  AND owner_id = ?
  AND plugin_id = ?
  AND "order" = ?
  AND next_pass = ?
  AND proposes_speed = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_stream_grant table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_stream_grant_no_update",
        """
        CREATE TRIGGER live_stream_grant_no_update
        BEFORE UPDATE ON live_stream_grant
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_stream_grant_no_delete",
        """
        CREATE TRIGGER live_stream_grant_no_delete
        BEFORE DELETE ON live_stream_grant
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


def _off_card(accepted: dict[str, object]) -> None:
    for name in _OFF_CARD:
        if name in accepted and accepted[name] is not None:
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


def _choice(accepted: dict[str, object], field: str) -> int:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not bool:
        raise ObservationError("history_rewrite")
    return 1 if value else 0


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _place(accepted: dict[str, object]) -> int:
    if "order" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["order"]
    if type(value) is not int or value < 0:
        raise ObservationError("history_rewrite")
    return value


def _issuer(accepted: dict[str, object]) -> str:
    if "issued_by" not in accepted:
        return _ISSUED
    value = accepted["issued_by"]
    if type(value) is not str or value != _ISSUED:
        raise ObservationError("history_rewrite")
    return _ISSUED


def _grant_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    owner_id = _plain(accepted, "owner_id")
    plugin_id = _plain(accepted, "plugin_id")
    _off_card(accepted)
    place = _place(accepted)
    return (
        kind,
        node_id,
        owner_id,
        plugin_id,
        place,
        _choice(accepted, "next_pass"),
        _choice(accepted, "proposes_speed"),
        _issuer(accepted),
        _bit(accepted, "covers_stream"),
        _false_bit(accepted, "writes_position"),
        _bit(accepted, "accepted"),
        _bit(accepted, "readable"),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:7]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_stream_grant(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    owner_id: object,
    plugin_id: object,
    order: object,
    covers_stream: object,
    live: object,
    proposes_speed: object = False,
    inside_grant: object = True,
    issued_by: object = "node",
    joins: object = False,
    writes_position: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted grant. The same six do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_stream_grant(
        node_id=node_id,
        owner_id=owner_id,
        plugin_id=plugin_id,
        order=order,
        covers_stream=covers_stream,
        live=live,
        proposes_speed=proposes_speed,
        inside_grant=inside_grant,
        issued_by=issued_by,
        joins=joins,
        writes_position=writes_position,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "stored" in accepted and type(accepted["stored"]) is not bool:
        return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _grant_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
