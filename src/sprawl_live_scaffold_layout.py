"""Store one live scaffold layout after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A layout is written only after check_scaffold_layout accepts it.
This module does not copy those rules.
The check returns kind scaffold_layout, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
A missing readable bit still records the row.
The readable bit on the row is true.
Kind and stored follow the scaffold label row.
The table is live_scaffold_layout.
This is not live_scaffold_label.
This store does not call that store.
This store does not call the conditioning store.
The label row is not replaced.
Two cards are a workstation note.
The protocol does not assign a stage to a card, and it does not require two.
No card still shows the room.
One card may present the paint.
viewer_id stays on the row and is the key.
A missing viewer_id is history_rewrite.
An empty viewer_id is history_rewrite.
A string subclass of that viewer_id is history_rewrite.
gpu_count stays on the row and is the key.
A missing gpu_count is history_rewrite.
A gpu_count whose type is not int is history_rewrite.
A bool is not an int.
A negative gpu_count is history_rewrite.
Zero is a row when presented is scaffold.
presented stays on the row and is the key.
It is scaffold or neural.
A missing presented is history_rewrite.
A presented whose type is not str is history_rewrite.
A string subclass of that presented is history_rewrite.
A presented outside those two is history_rewrite.
A gpu_count of zero whose presented is not scaffold is history_rewrite.
card_index and stage_on_card stay off the row.
A planted one of those is history_rewrite.
A null one of those still records the row and stays off it.
requires_two and assigns stay on the row as false and are not the key.
A true one of those is history_rewrite.
A missing one still records as false.
Those two flags are not the key.
A different one of those for the same four is history_rewrite.
Uniqueness is node_id, viewer_id, gpu_count, and presented.
The same four do not write again.
The check does not assign a card.
This store does not assign a card.
A missing kind still records as scaffold_layout.
A kind that is not that plain string is history_rewrite.
A string subclass of that kind is history_rewrite.
A stored bit whose type is not bool returns the result without a write.
stored true is history_rewrite.
A false closed flag still records the row and stays off it.
A true stores flag is history_rewrite.
A false stores flag still records the row and stays off it.
A non-bool joins that the check accepts still records, and joins stays false on the return.
The table is append-only.
No lamport, fee, or signature column.
There is no balance column.
This module does not call Solana.
It does not import the node runtime.
It does not join.
It does not assign a card.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_scaffold_layout import ObservationError, check_scaffold_layout

_TABLE = "live_scaffold_layout"
_KIND = "scaffold_layout"
_SHOWN = ("scaffold", "neural")
_FALSE = (
    "requires_two",
    "assigns",
)
_OFF_CARD = (
    "card_index",
    "stage_on_card",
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
CREATE TABLE IF NOT EXISTS live_scaffold_layout (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    viewer_id TEXT NOT NULL,
    gpu_count INTEGER NOT NULL,
    presented TEXT NOT NULL,
    requires_two INTEGER NOT NULL,
    assigns INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_scaffold_layout (
    kind,
    node_id,
    viewer_id,
    gpu_count,
    presented,
    requires_two,
    assigns,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    viewer_id,
    gpu_count,
    presented,
    requires_two,
    assigns,
    accepted,
    readable
FROM live_scaffold_layout
WHERE node_id = ?
  AND viewer_id = ?
  AND gpu_count = ?
  AND presented = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_scaffold_layout table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_scaffold_layout_no_update",
        """
        CREATE TRIGGER live_scaffold_layout_no_update
        BEFORE UPDATE ON live_scaffold_layout
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_scaffold_layout_no_delete",
        """
        CREATE TRIGGER live_scaffold_layout_no_delete
        BEFORE DELETE ON live_scaffold_layout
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


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _count(accepted: dict[str, object]) -> int:
    if "gpu_count" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["gpu_count"]
    if type(value) is not int or value < 0:
        raise ObservationError("history_rewrite")
    return value


def _shown(accepted: dict[str, object]) -> str:
    if "presented" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["presented"]
    if type(value) is not str or value not in _SHOWN:
        raise ObservationError("history_rewrite")
    return value


def _layout_key(accepted: dict[str, object]) -> tuple[object, ...]:
    kind = _row_kind(accepted)
    node_id = _plain(accepted, "node_id")
    viewer_id = _plain(accepted, "viewer_id")
    gpu_count = _count(accepted)
    presented = _shown(accepted)
    if gpu_count == 0 and presented != "scaffold":
        raise ObservationError("history_rewrite")
    _off_card(accepted)
    flags = tuple(_false_bit(accepted, field) for field in _FALSE)
    return (
        kind,
        node_id,
        viewer_id,
        gpu_count,
        presented,
        *flags,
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


def store_scaffold_layout(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    viewer_id: object,
    gpu_count: object,
    presented: object,
    card_index: object = None,
    stage_on_card: object = None,
    requires_two: object = False,
    assigns: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted layout. The same four do not write again."""
    if not isinstance(conn, sqlite3.Connection):
        raise ObservationError("bad_store")
    accepted = check_scaffold_layout(
        node_id=node_id,
        viewer_id=viewer_id,
        gpu_count=gpu_count,
        presented=presented,
        card_index=card_index,
        stage_on_card=stage_on_card,
        requires_two=requires_two,
        assigns=assigns,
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
    key = _layout_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
