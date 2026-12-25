"""Store one live movement request after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A request is written only after check_movement_request accepts it.
This module does not copy those rules.
The check returns kind movement_request, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin code share row.
A missing kind still records the row.
A plain kind of movement_request is the same row.
A kind that is not a movement request returns without a write.
A kind that is a string subclass of movement_request is history_rewrite.
A kind that is a string subclass of another word returns without a write.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool returns without a write.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write.
Section 21 is one ask.
A delta names dx, dy, and dz.
An absolute request names target_x, target_y, and target_z.
Those numbers are the ask.
They are not the stored position.
The node is the one that would decide.
controlled_by is node.
A player, a client, or a plugin does not decide on this record.
A dictated position is refused.
A request that writes the position is refused.
The check does not accept, does not commit, does not draw, and does not join.
The row records node_id, user_id, form, dx, dy, dz, target_x, target_y,
and target_z, plus controlled_by, the accepted bit, and that the row is
readable.
A None from the check is NULL on the row for the six numbers.
NULL is not 0.
0 is a real ask.
The six number columns are BLOB so SQLite does not turn an int into a
float or a whole-number float into an int.
An int and the same float are different asks.
Uniqueness is node_id, user_id, form, dx, dy, dz, target_x, target_y,
and target_z.
The same nine do not write again.
A delta and an absolute are different rows.
A different number is another row.
controlled_by stays on the row and is not the key.
A different controlled_by for the same nine is history_rewrite and leaves
the row.
On a delta, a missing dx, dy, or dz is history_rewrite.
A missing target records as NULL.
A number in a target is history_rewrite.
On an absolute request, a missing target_x, target_y, or target_z is
history_rewrite.
A missing dx, dy, or dz records as NULL.
A number in a delta component is history_rewrite.
A missing form is history_rewrite.
A form that is not the plain string delta or absolute is history_rewrite.
A returned form that is a string subclass is history_rewrite.
controlled_by missing records as node.
A controlled_by that is not the plain string node is history_rewrite.
A returned node id or user id that is missing, not a plain string, or
empty is history_rewrite.
A returned number whose type is not int or float, including a bool, is
history_rewrite.
A non-finite number is history_rewrite.
The check uses type is str.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
dictates, writes_position, accepts, commits, guess, granted_write, joins,
holds_sol, writes_balance, routes_sol, and stored stay off the row.
The check returns each of those false on an accepted reading.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A stored bit that is not a bool returns without a write before that rule.
A result that names a balance, an internal economy, plugin object
semantics, or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not accept a move, does not commit a position, does not draw,
and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import math
import sqlite3
import struct

from sprawl_movement_request import (
    ObservationError,
    check_movement_request,
)

_TABLE = "live_movement_request"
_KIND = "movement_request"
_FORMS = frozenset({"delta", "absolute"})
_ASKS = ("dx", "dy", "dz", "target_x", "target_y", "target_z")
_DELTA = ("dx", "dy", "dz")
_TARGET = ("target_x", "target_y", "target_z")
_OFF = (
    "dictates",
    "writes_position",
    "accepts",
    "commits",
    "guess",
    "granted_write",
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_movement_request (
    kind TEXT NOT NULL,
    node_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    form TEXT NOT NULL,
    dx BLOB,
    dy BLOB,
    dz BLOB,
    target_x BLOB,
    target_y BLOB,
    target_z BLOB,
    controlled_by TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL
)
"""

_INSERT = """
INSERT INTO live_movement_request (
    kind,
    node_id,
    user_id,
    form,
    dx,
    dy,
    dz,
    target_x,
    target_y,
    target_z,
    controlled_by,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    node_id,
    user_id,
    form,
    dx,
    dy,
    dz,
    target_x,
    target_y,
    target_z,
    controlled_by,
    accepted,
    readable
FROM live_movement_request
WHERE node_id = ? AND user_id = ? AND form = ?
  AND dx IS ? AND dy IS ? AND dz IS ?
  AND target_x IS ? AND target_y IS ? AND target_z IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_movement_request table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_movement_request_no_update",
        """
        CREATE TRIGGER live_movement_request_no_update
        BEFORE UPDATE ON live_movement_request
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_movement_request_no_delete",
        """
        CREATE TRIGGER live_movement_request_no_delete
        BEFORE DELETE ON live_movement_request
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


def _plain(accepted: dict[str, object], field: str) -> str:
    if field not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted[field]
    if type(value) is not str or value == "":
        raise ObservationError("history_rewrite")
    return value


def _form(accepted: dict[str, object]) -> str:
    if "form" not in accepted:
        raise ObservationError("history_rewrite")
    form = accepted["form"]
    if type(form) is not str or form not in _FORMS:
        raise ObservationError("history_rewrite")
    return form


def _controlled(accepted: dict[str, object]) -> str:
    if "controlled_by" not in accepted:
        return "node"
    value = accepted["controlled_by"]
    if type(value) is not str or value != "node":
        raise ObservationError("history_rewrite")
    return "node"


def _pack(value: object) -> bytes:
    if type(value) is int:
        return b"i" + str(value).encode("ascii")
    if type(value) is float and math.isfinite(value):
        return b"f" + struct.pack(">d", value)
    raise ObservationError("history_rewrite")


def _asks(accepted: dict[str, object], form: str) -> tuple[bytes | None, ...]:
    needed = _DELTA if form == "delta" else _TARGET
    packed: list[bytes | None] = []
    for name in _ASKS:
        value = accepted.get(name, None)
        missing = name not in accepted or value is None
        if name in needed:
            if missing:
                raise ObservationError("history_rewrite")
            packed.append(_pack(value))
        elif missing:
            packed.append(None)
        else:
            raise ObservationError("history_rewrite")
    return tuple(packed)


def _request_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    node_id = _plain(accepted, "node_id")
    user_id = _plain(accepted, "user_id")
    form = _form(accepted)
    asks = _asks(accepted, form)
    controlled_by = _controlled(accepted)
    if "accepted" in accepted:
        accepted_bit = accepted["accepted"]
        if type(accepted_bit) is not bool or accepted_bit is not True:
            raise ObservationError("history_rewrite")
    return (kind, node_id, user_id, form, *asks, controlled_by, 1, 1)


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, key[1:10]).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_movement_request(
    conn: sqlite3.Connection,
    *,
    node_id: object,
    user_id: object,
    form: object,
    controlled_by: object,
    dx: object = None,
    dy: object = None,
    dz: object = None,
    target_x: object = None,
    target_y: object = None,
    target_z: object = None,
    dictates: object = False,
    writes_position: object = False,
    accepts: object = False,
    commits: object = False,
    guess: object = False,
    granted_write: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted ask. The same nine do not write again."""
    accepted = check_movement_request(
        node_id=node_id,
        user_id=user_id,
        form=form,
        controlled_by=controlled_by,
        dx=dx,
        dy=dy,
        dz=dz,
        target_x=target_x,
        target_y=target_y,
        target_z=target_z,
        dictates=dictates,
        writes_position=writes_position,
        accepts=accepts,
        commits=commits,
        guess=guess,
        granted_write=granted_write,
        joins=joins,
        holds_sol=holds_sol,
        writes_balance=writes_balance,
        routes_sol=routes_sol,
    )
    if "kind" in accepted and accepted["kind"] != _KIND:
        return accepted
    if "kind" in accepted and type(accepted["kind"]) is not str:
        raise ObservationError("history_rewrite")
    for field in ("stored", "readable"):
        if field in accepted and type(accepted[field]) is not bool:
            return accepted
    if accepted.get("stored", False) is not False:
        raise ObservationError("history_rewrite")
    if "readable" in accepted and accepted["readable"] is not True:
        raise ObservationError("history_rewrite")
    _no_balance(accepted)
    key = _request_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
