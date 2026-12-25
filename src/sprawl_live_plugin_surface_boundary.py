"""Store one live plugin surface boundary after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin surface boundary is written only after check_plugin_surface_boundary
accepts it.
This module does not copy those rules.
The check returns kind plugin_surface_boundary, readable true, and stored
false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin envelope shape row.
A missing kind still records the row.
A plain kind of plugin_surface_boundary is the same row.
A kind that is not plugin_surface_boundary is history_rewrite.
A kind that is a string subclass is history_rewrite.
A string subclass of another word is history_rewrite.
A readable bit that is missing still records the row.
A readable bit that is false is history_rewrite.
A readable bit that is not a bool is history_rewrite.
A missing stored bit still records the row.
The row does not have a stored column.
Stored false still records the row.
Stored true is history_rewrite.
A stored bit that is not a bool returns without a write before that rule.
The check has no plugin id, no node id, and no user id.
This store does not add any of them.
One reading is one name.
The name is one plain string from the known set.
The known set is the section 14 contract list plus the section 7 examples.
A name outside that set is not decided here.
The session matrix stays in sprawl_plugin_client_ops.py.
Surface kinds stay in sprawl_plugin_inspect.py.
This store does not call those modules.
The check does not answer an operation and does not join.
The row records kind, name, listed, contract, implemented, example, and
wider_design, plus the accepted bit and that the row is readable.
The bools are integers.
Uniqueness is name.
The same name does not write again.
Another name is another row.
name is never NULL.
listed, contract, implemented, example, and wider_design stay on the row
and are not the key.
A different one of those bits for the same name is history_rewrite and
leaves the row.
listed and contract are the same bit.
implemented is true only when the name is listed and the name is not
inspect.get.
example is true for room.on_join_request, room.on_message,
room.on_policy_change, object.on_state_change, object.on_position_change,
room.allow_join, room.deny_join, and inspect.get.
wider_design is true only when example is true and implemented is false.
A missing name, an empty name, or a name whose type is not str is
history_rewrite.
A returned name that is not in the known set is history_rewrite.
A string subclass of a name is history_rewrite.
listed or contract missing records as the bit for that name.
implemented, example, or wider_design missing records as the bit for that
name.
A present bit that does not match the name, or that is not a bool, is
history_rewrite.
unlisted_examples stays off the row.
It is not a closed flag.
The check returns it on every accepted reading.
A missing unlisted_examples still records the row.
The exact tuple still records the row and stays off it.
A list, a different order, a different name, an empty tuple, or a string
subclass inside the tuple is history_rewrite.
The check uses type is str and type is bool.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store does not split the shared codes.
The store keeps the check's defaults: claims_implemented false,
denies_implemented false, claims_contract false, denies_contract false,
claims_wider false, denies_wider false, claims_frozen false, answers false,
joins false, holds_sol false, writes_balance false, and routes_sol false.
name has no default.
The store passes it through.
answered, frozen, joins, holds_sol, writes_balance, routes_sol, stored,
claims_implemented, denies_implemented, claims_contract, denies_contract,
claims_wider, denies_wider, claims_frozen, and answers stay off the row.
The check returns answered, frozen, joins, holds_sol, writes_balance,
routes_sol, and stored false on an accepted reading.
It does not return the claim flags.
A missing one still records the row.
One that is not false is history_rewrite.
A string subclass of one of them is history_rewrite.
A result that names a balance, an internal economy, plugin object semantics,
or a fee is history_rewrite when that value is not false.
A false closed flag still records the row and stays off it.
The table is append-only.
No lamport, fee, or signature column.
This module does not call Solana.
It does not import the node runtime.
It does not answer an operation and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_surface_boundary import (
    ObservationError,
    check_plugin_surface_boundary,
)

_TABLE = "live_plugin_surface_boundary"
_KIND = "plugin_surface_boundary"
_UNLISTED = (
    "room.on_message",
    "room.on_policy_change",
    "object.on_state_change",
    "object.on_position_change",
)
_LISTED_IMPLEMENTED = (
    "host.get_context",
    "host.get_permissions",
    "signal.subscribe",
    "signal.unsubscribe",
    "action.execute",
    "plugin.call",
    "event.ack",
    "host.ready",
    "host.delegate",
    "plugin.dispatch",
    "resident.wake",
    "user.datastream.request",
    "user.datastream.list",
    "user.datastream.revoke",
    "global.message.send",
    "global.message.list",
    "network.fetch",
    "files.read",
    "files.write",
    "files.list",
    "artifacts.list",
    "sound.publish",
    "status.set",
    "status.read",
)
_LISTED_EXAMPLE = (
    "room.on_join_request",
    "room.allow_join",
    "room.deny_join",
)
_INSPECT = "inspect.get"
_BITS = {
    name: {
        "listed": True,
        "contract": True,
        "implemented": True,
        "example": False,
        "wider_design": False,
    }
    for name in _LISTED_IMPLEMENTED
}
_BITS.update(
    {
        name: {
            "listed": True,
            "contract": True,
            "implemented": True,
            "example": True,
            "wider_design": False,
        }
        for name in _LISTED_EXAMPLE
    }
)
_BITS[_INSPECT] = {
    "listed": True,
    "contract": True,
    "implemented": False,
    "example": True,
    "wider_design": True,
}
_BITS.update(
    {
        name: {
            "listed": False,
            "contract": False,
            "implemented": False,
            "example": True,
            "wider_design": True,
        }
        for name in _UNLISTED
    }
)
_OFF = (
    "answered",
    "frozen",
    "joins",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "claims_implemented",
    "denies_implemented",
    "claims_contract",
    "denies_contract",
    "claims_wider",
    "denies_wider",
    "claims_frozen",
    "answers",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_surface_boundary (
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    listed INTEGER NOT NULL,
    contract INTEGER NOT NULL,
    implemented INTEGER NOT NULL,
    example INTEGER NOT NULL,
    wider_design INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (name)
)
"""

_INSERT = """
INSERT INTO live_plugin_surface_boundary (
    kind,
    name,
    listed,
    contract,
    implemented,
    example,
    wider_design,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    name,
    listed,
    contract,
    implemented,
    example,
    wider_design,
    accepted,
    readable
FROM live_plugin_surface_boundary
WHERE name = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_surface_boundary table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_surface_boundary_no_update",
        """
        CREATE TRIGGER live_plugin_surface_boundary_no_update
        BEFORE UPDATE ON live_plugin_surface_boundary
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_surface_boundary_no_delete",
        """
        CREATE TRIGGER live_plugin_surface_boundary_no_delete
        BEFORE DELETE ON live_plugin_surface_boundary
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


def _unlisted(accepted: dict[str, object]) -> None:
    if "unlisted_examples" not in accepted:
        return
    value = accepted["unlisted_examples"]
    if type(value) is not tuple or len(value) != len(_UNLISTED):
        raise ObservationError("history_rewrite")
    for item, expected in zip(value, _UNLISTED):
        if type(item) is not str or item != expected:
            raise ObservationError("history_rewrite")


def _row_kind(accepted: dict[str, object]) -> str:
    if "kind" not in accepted:
        return _KIND
    value = accepted["kind"]
    if type(value) is not str or value != _KIND:
        raise ObservationError("history_rewrite")
    return _KIND


def _name(accepted: dict[str, object]) -> str:
    if "name" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["name"]
    if type(value) is not str or value not in _BITS:
        raise ObservationError("history_rewrite")
    return value


def _match_bit(accepted: dict[str, object], field: str, expected: bool) -> int:
    if field not in accepted:
        return 1 if expected else 0
    value = accepted[field]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _accepted_bit(accepted: dict[str, object]) -> int:
    if "accepted" not in accepted:
        return 1
    value = accepted["accepted"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _readable(accepted: dict[str, object]) -> int:
    if "readable" not in accepted:
        return 1
    value = accepted["readable"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


def _boundary_key(accepted: dict[str, object]) -> tuple[object, ...]:
    name = _name(accepted)
    bits = _BITS[name]
    return (
        _row_kind(accepted),
        name,
        _match_bit(accepted, "listed", bits["listed"]),
        _match_bit(accepted, "contract", bits["contract"]),
        _match_bit(accepted, "implemented", bits["implemented"]),
        _match_bit(accepted, "example", bits["example"]),
        _match_bit(accepted, "wider_design", bits["wider_design"]),
        _accepted_bit(accepted),
        _readable(accepted),
    )


def _fetch(
    conn: sqlite3.Connection,
    key: tuple[object, ...],
) -> tuple[object, ...] | None:
    if not _table_exists(conn):
        return None
    return conn.execute(_READ, (key[1],)).fetchone()


def _same(row: tuple[object, ...], key: tuple[object, ...]) -> bool:
    if len(row) != len(key):
        return False
    for index, expected in enumerate(key):
        if row[index] != expected:
            return False
    return True


def store_plugin_surface_boundary(
    conn: sqlite3.Connection,
    *,
    name: object,
    claims_implemented: object = False,
    denies_implemented: object = False,
    claims_contract: object = False,
    denies_contract: object = False,
    claims_wider: object = False,
    denies_wider: object = False,
    claims_frozen: object = False,
    answers: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same name does not write again."""
    accepted = check_plugin_surface_boundary(
        name=name,
        claims_implemented=claims_implemented,
        denies_implemented=denies_implemented,
        claims_contract=claims_contract,
        denies_contract=denies_contract,
        claims_wider=claims_wider,
        denies_wider=denies_wider,
        claims_frozen=claims_frozen,
        answers=answers,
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
    _unlisted(accepted)
    key = _boundary_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
