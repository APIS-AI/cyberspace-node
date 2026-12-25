"""Store one live skeleton portal result after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A result is written only after check_skeleton_portal_result accepts it.
This module does not copy those rules.
The check returns the operation and the accepted bit, so those stay on the row.
create_pair also returns usable false.
place_end also returns usable.
inspect_room_portals, update_access, and reject_invalid return only the
operation and the accepted bit.
A traverse also returns the destination room, the destination anchor, the
source portal, the destination portal, and the rule bit.
The check does not return a kind, a both-ends bit, a fee, a readable bit,
or a stored bit.
The row records the kind, the operation, the accepted bit, and that the row
is readable.
Usable is on the row when the check returns it.
When the check does not return usable, that column is null.
A null is not a stored claim.
A traverse answer is on the row when the check returns it.
When the check does not return a traverse answer, that column is null.
The kind is skeleton_portal_result.
The accepted bit is true.
Sections 9.4 and 9.6 are the portal operations and the traversal result.
The operations are create a pair, place an end, inspect the room portals,
update access, reject an invalid portal, and traverse.
A fee is refused before any other check.
The both-ends bit and a fee stay off the row.
A balance stays off the row.
A SOL hold, a written balance, a routed balance, and a portal fee stay off
the row.
Uniqueness is the operation and the fields the check returned for it.
A bare operation is one row.
The same bare operation does not write again.
create_pair is one row.
The usable bit on that row is false.
A both-ends bit does not write create_pair again.
place_end is one row for each usable bit the check returns.
A traverse is one row for the destination room, the destination anchor,
the source portal, the destination portal, and the rule bit.
The same traverse does not write again.
A different operation is another row.
A different usable bit on place_end is another row.
A different traverse answer is another row.
A different rule bit is another row.
An operation of only spaces is not a row.
A case-different operation is not a row.
An empty operation is not a row.
A traverse answer of only spaces is a row when the check accepts it.
An empty traverse answer is not a row.
A different accepted bit for that result is history_rewrite and leaves
the row.
A different readable bit for that result is history_rewrite and leaves
the row.
A kind that is not skeleton portal result returns without a write.
A missing kind still records the row.
A kind that is not a string and is not skeleton portal result returns
without a write.
A kind that is a string subclass of skeleton portal result is
history_rewrite.
A returned operation that is missing, not a string, empty, a string
subclass, or not one of the six is history_rewrite.
A string subclass is not a string.
A string subclass of an operation passes the check when the value matches
and is history_rewrite.
It is not a row.
A returned usable bit that is missing or not a bool, on an operation that
returns one, is history_rewrite.
A returned traverse answer that is missing, not a string, empty, or a
string subclass is history_rewrite.
A string subclass of a traverse answer passes the check and is
history_rewrite.
It is not a row.
A returned rule bit that is missing or not a bool is history_rewrite.
An accepted bit that is missing, not a bool, or not true is history_rewrite.
A readable bit that is false is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is not a bool returns without a write.
A stored bit that is true is history_rewrite.
A stored bit that is missing still records the row.
A stored bit that is not a bool returns without a write.
A result that names a both-ends bit, a fee, a balance, a SOL hold, an
internal economy, or plugin object semantics is history_rewrite when that
value is not false.
A result that names usable, or a traverse answer, on an operation that
does not return it is history_rewrite when that value is not false.
A false closed flag on the result still records the row and stays off it.
A missing closed flag still records the row.
A string subclass of a field the check does not return still records the
row when the operation is a plain string and the returned fields are plain.
The subclass does not stay on the row.
A fee that is not missing is economy_refused.
That refusal is checked before the operation.
An empty fee is economy_refused.
A missing traverse answer is answer_missing.
An empty traverse answer is answer_missing.
A rule bit that is not exactly true or exactly false is answer_missing.
Any other operation is op_unknown.
An operation of only spaces is op_unknown.
A case-different operation is op_unknown.
An operation that is not a string is op_unknown.
The check uses identity with True for the both-ends bit on place_end.
It does not require a bool.
create_pair does not read the both-ends bit.
A non-bool the check accepts is the same row and stays off it.
The store does not add a bool rule.
A fee, a missing answer, and an unknown operation write nothing.
A hold of SOL, a written balance, a routed balance, and a portal fee
write nothing when the result names them.
The check does not take those flags except fee, and a fee is refused.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not decide that a result is valid.
It does not traverse.
It does not store a both-ends bit or a fee.
It does not store a private key.
It does not collect a portal fee.
The claim is readable.
The operation is one section 9.4 operation the check returned.
A traverse answer is the section 9.6 answer the check returned.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_skeleton_portal_result import (
    ObservationError,
    check_skeleton_portal_result,
)

_TABLE = "live_skeleton_portal_result"
_KIND = "skeleton_portal_result"
_BARE = frozenset({"inspect_room_portals", "update_access", "reject_invalid"})
_USABLE = frozenset({"create_pair", "place_end"})
_TRAVERSE = "traverse"
_OPS = _BARE | _USABLE | frozenset({_TRAVERSE})
_TRAVERSE_FIELDS = (
    "destination_room",
    "destination_anchor",
    "source_portal",
    "destination_portal",
)
_CLOSED = (
    "both_ends_placed",
    "fee",
    "balance",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "internal_economy",
    "plugin_object_semantics",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_skeleton_portal_result (
    kind TEXT NOT NULL,
    operation TEXT NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    usable INTEGER,
    destination_room TEXT,
    destination_anchor TEXT,
    source_portal TEXT,
    destination_portal TEXT,
    rule_applied INTEGER
)
"""

_INDEX = """
CREATE UNIQUE INDEX IF NOT EXISTS live_skeleton_portal_result_identity
ON live_skeleton_portal_result (
    kind,
    operation,
    ifnull(usable, 2),
    ifnull(destination_room, ''),
    ifnull(destination_anchor, ''),
    ifnull(source_portal, ''),
    ifnull(destination_portal, ''),
    ifnull(rule_applied, 2)
)
"""

_INSERT = """
INSERT INTO live_skeleton_portal_result (
    kind, operation, accepted, readable, usable,
    destination_room, destination_anchor, source_portal,
    destination_portal, rule_applied
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT kind, operation, accepted, readable, usable,
       destination_room, destination_anchor, source_portal,
       destination_portal, rule_applied
FROM live_skeleton_portal_result
WHERE kind = ? AND operation = ?
  AND usable IS ?
  AND destination_room IS ?
  AND destination_anchor IS ?
  AND source_portal IS ?
  AND destination_portal IS ?
  AND rule_applied IS ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_skeleton_portal_result table and no other table."""
    conn.execute(_CREATE)
    conn.execute(_INDEX)
    _ensure_trigger(
        conn,
        "live_skeleton_portal_result_no_update",
        """
        CREATE TRIGGER live_skeleton_portal_result_no_update
        BEFORE UPDATE ON live_skeleton_portal_result
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_skeleton_portal_result_no_delete",
        """
        CREATE TRIGGER live_skeleton_portal_result_no_delete
        BEFORE DELETE ON live_skeleton_portal_result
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


def _absent(accepted: dict[str, object], names: tuple[str, ...]) -> None:
    for name in names:
        if name in accepted and accepted[name] is not False:
            raise ObservationError("history_rewrite")


def _result_key(accepted: dict[str, object]) -> tuple[object, ...]:
    if "kind" in accepted:
        kind = accepted["kind"]
        if type(kind) is not str or kind != _KIND:
            raise ObservationError("history_rewrite")
    else:
        kind = _KIND
    operation = accepted.get("operation")
    if type(operation) is not str or operation not in _OPS:
        raise ObservationError("history_rewrite")
    accepted_bit = accepted.get("accepted")
    if type(accepted_bit) is not bool or accepted_bit is not True:
        raise ObservationError("history_rewrite")
    if operation in _BARE:
        _absent(accepted, ("usable",) + _TRAVERSE_FIELDS + ("rule_applied",))
        return (kind, operation, 1, 1, None, None, None, None, None, None)
    if operation in _USABLE:
        if "usable" not in accepted or type(accepted["usable"]) is not bool:
            raise ObservationError("history_rewrite")
        _absent(accepted, _TRAVERSE_FIELDS + ("rule_applied",))
        usable = 1 if accepted["usable"] is True else 0
        return (kind, operation, 1, 1, usable, None, None, None, None, None)
    _absent(accepted, ("usable",))
    texts: list[str] = []
    for name in _TRAVERSE_FIELDS:
        value = accepted.get(name)
        if type(value) is not str or value == "":
            raise ObservationError("history_rewrite")
        texts.append(value)
    rule = accepted.get("rule_applied")
    if type(rule) is not bool:
        raise ObservationError("history_rewrite")
    return (
        kind,
        operation,
        1,
        1,
        None,
        texts[0],
        texts[1],
        texts[2],
        texts[3],
        1 if rule is True else 0,
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(
        _READ,
        (key[0], key[1], key[4], key[5], key[6], key[7], key[8], key[9]),
    ).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_skeleton_portal_result(
    conn: sqlite3.Connection,
    *,
    operation: object,
    destination_room: object = None,
    destination_anchor: object = None,
    source_portal: object = None,
    destination_portal: object = None,
    rule_applied: object = None,
    both_ends_placed: object = False,
    fee: object = None,
) -> dict[str, object]:
    """Store one accepted result. The same returned result does not write again."""
    accepted = check_skeleton_portal_result(
        operation=operation,
        destination_room=destination_room,
        destination_anchor=destination_anchor,
        source_portal=source_portal,
        destination_portal=destination_portal,
        rule_applied=rule_applied,
        both_ends_placed=both_ends_placed,
        fee=fee,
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
    key = _result_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
