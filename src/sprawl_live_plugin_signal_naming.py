"""Store one live plugin signal name after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin signal name is written only after check_plugin_signal_naming
accepts it.
This module does not copy those rules.
The check returns kind plugin_signal_naming, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin subscribe result row.
The check has no plugin id, no node id, and no user id.
This store does not add any of them.
This store does not subscribe and does not add a name.
It does not call sprawl_plugin_signal_catalog.py.
The catalog stays in SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md.
One reading is one signal.
Uniqueness is signal.
The same signal does not write again.
Another signal is another row.
signal is never NULL.
explicit, namespaced, example, examples, examples_complete, catalog,
catalog_here, model, and universe stay on the row and are not the key.
A different one of those for the same signal is history_rewrite and leaves
the row.
The name is one explicit namespaced token pair.
The store does not limit the row to the five examples or to the
subscribe-result signal set.
resident.wake and shard.on_open are rows.
example is true only for room.on_join_request, room.on_message,
room.on_policy_change, object.on_state_change, and object.on_position_change.
Those five are examples.
They are not the catalog.
examples on the row is those five names in that order, separated by a
newline, with no trailing newline.
examples_complete is false on every row.
catalog is SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md on every row.
catalog_here is false.
model is subscription.
universe is false.
explicit is true.
namespaced is true.
The check does not freeze the name set.
The row records kind, signal, explicit, namespaced, example, examples,
examples_complete, catalog, catalog_here, model, and universe, plus the
accepted bit and that the row is readable.
The bools are integers.
examples, catalog, and model are text and are never empty.
A missing kind still records the row.
A plain kind of plugin_signal_naming is the same row.
A kind that is not plugin_signal_naming is history_rewrite.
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
A missing signal, an empty signal, or a signal whose type is not str is
history_rewrite.
A string subclass of a signal is history_rewrite.
A returned signal that contains whitespace, that does not split into exactly
two non-empty parts, or whose parts are not tokens, is history_rewrite.
A token starts with a lowercase letter and continues with lowercase letters,
digits, or underscores.
The store does not refuse an input the check accepts.
explicit missing records as true.
False, or a value that is not a bool, is history_rewrite.
namespaced missing records as true.
False, or a value that is not a bool, is history_rewrite.
example missing records as true when the signal is one of the five examples
and false otherwise.
A present example that is not a bool, or that is not that bit, is
history_rewrite.
examples missing records as the five names in check order joined by a newline.
A present examples whose type is not tuple is history_rewrite.
A tuple subclass is history_rewrite.
A tuple that is not those five plain strings in that order is history_rewrite.
A string subclass of one of those names is history_rewrite.
The row stores the newline text, not the tuple.
examples_complete missing records as false.
True, or a value that is not a bool, is history_rewrite.
catalog missing records as SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md.
A present catalog whose type is not str, or that is not that plain string,
is history_rewrite.
A string subclass of a catalog is history_rewrite.
catalog_here missing records as false.
True, or a value that is not a bool, is history_rewrite.
model missing records as subscription.
A present model whose type is not str, or that is not that plain string, is
history_rewrite.
A string subclass of a model is history_rewrite.
universe missing records as false.
True, or a value that is not a bool, is history_rewrite.
The check uses type is str and type is bool.
A string subclass is not a string.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: owns_catalog false,
examples_are_catalog false, defines_universe false, denies_model false,
adds_name false, subscribes false, freezes false, joins false,
holds_sol false, writes_balance false, and routes_sol false.
signal has no default.
The store passes it through.
owns_catalog, examples_are_catalog, defines_universe, denies_model,
adds_name, subscribes, freezes, joins, subscribed, holds_sol,
writes_balance, routes_sol, and stored stay off the row.
The check returns joins, subscribed, holds_sol, writes_balance, routes_sol,
and stored false on an accepted reading.
It does not return owns_catalog, examples_are_catalog, defines_universe,
denies_model, adds_name, subscribes, or freezes.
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
It does not subscribe, does not add a name, and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_signal_naming import ObservationError, check_plugin_signal_naming

_TABLE = "live_plugin_signal_naming"
_KIND = "plugin_signal_naming"
_EXAMPLES = (
    "room.on_join_request",
    "room.on_message",
    "room.on_policy_change",
    "object.on_state_change",
    "object.on_position_change",
)
_EXAMPLES_TEXT = "\n".join(_EXAMPLES)
_CATALOG = "SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md"
_MODEL = "subscription"
_OFF = (
    "owns_catalog",
    "examples_are_catalog",
    "defines_universe",
    "denies_model",
    "adds_name",
    "subscribes",
    "freezes",
    "joins",
    "subscribed",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_signal_naming (
    kind TEXT NOT NULL,
    signal TEXT NOT NULL,
    explicit INTEGER NOT NULL,
    namespaced INTEGER NOT NULL,
    example INTEGER NOT NULL,
    examples TEXT NOT NULL,
    examples_complete INTEGER NOT NULL,
    catalog TEXT NOT NULL,
    catalog_here INTEGER NOT NULL,
    model TEXT NOT NULL,
    universe INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (signal)
)
"""

_INSERT = """
INSERT INTO live_plugin_signal_naming (
    kind,
    signal,
    explicit,
    namespaced,
    example,
    examples,
    examples_complete,
    catalog,
    catalog_here,
    model,
    universe,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    signal,
    explicit,
    namespaced,
    example,
    examples,
    examples_complete,
    catalog,
    catalog_here,
    model,
    universe,
    accepted,
    readable
FROM live_plugin_signal_naming
WHERE signal = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_signal_naming table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_signal_naming_no_update",
        """
        CREATE TRIGGER live_plugin_signal_naming_no_update
        BEFORE UPDATE ON live_plugin_signal_naming
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_signal_naming_no_delete",
        """
        CREATE TRIGGER live_plugin_signal_naming_no_delete
        BEFORE DELETE ON live_plugin_signal_naming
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


def _token(value: str) -> bool:
    if value == "" or not ("a" <= value[0] <= "z"):
        return False
    return all(
        ("a" <= char <= "z") or char.isdigit() or char == "_" for char in value
    )


def _signal(accepted: dict[str, object]) -> str:
    if "signal" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["signal"]
    if type(value) is not str or value == "" or any(char.isspace() for char in value):
        raise ObservationError("history_rewrite")
    parts = value.split(".")
    if len(parts) != 2 or parts[0] == "" or parts[1] == "":
        raise ObservationError("history_rewrite")
    if not _token(parts[0]) or not _token(parts[1]):
        raise ObservationError("history_rewrite")
    return value


def _true_bit(accepted: dict[str, object], field: str) -> int:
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


def _example_bit(accepted: dict[str, object], signal: str) -> int:
    expected = signal in _EXAMPLES
    if "example" not in accepted:
        return 1 if expected else 0
    value = accepted["example"]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _examples_text(accepted: dict[str, object]) -> str:
    if "examples" not in accepted:
        return _EXAMPLES_TEXT
    value = accepted["examples"]
    if type(value) is not tuple or len(value) != len(_EXAMPLES):
        raise ObservationError("history_rewrite")
    for got, expected in zip(value, _EXAMPLES):
        if type(got) is not str or got != expected:
            raise ObservationError("history_rewrite")
    return _EXAMPLES_TEXT


def _plain_word(accepted: dict[str, object], field: str, expected: str) -> str:
    if field not in accepted:
        return expected
    value = accepted[field]
    if type(value) is not str or value != expected:
        raise ObservationError("history_rewrite")
    return expected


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


def _naming_key(accepted: dict[str, object]) -> tuple[object, ...]:
    signal = _signal(accepted)
    return (
        _row_kind(accepted),
        signal,
        _true_bit(accepted, "explicit"),
        _true_bit(accepted, "namespaced"),
        _example_bit(accepted, signal),
        _examples_text(accepted),
        _false_bit(accepted, "examples_complete"),
        _plain_word(accepted, "catalog", _CATALOG),
        _false_bit(accepted, "catalog_here"),
        _plain_word(accepted, "model", _MODEL),
        _false_bit(accepted, "universe"),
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


def store_plugin_signal_naming(
    conn: sqlite3.Connection,
    *,
    signal: object,
    owns_catalog: object = False,
    examples_are_catalog: object = False,
    defines_universe: object = False,
    denies_model: object = False,
    adds_name: object = False,
    subscribes: object = False,
    freezes: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same signal does not write again."""
    accepted = check_plugin_signal_naming(
        signal=signal,
        owns_catalog=owns_catalog,
        examples_are_catalog=examples_are_catalog,
        defines_universe=defines_universe,
        denies_model=denies_model,
        adds_name=adds_name,
        subscribes=subscribes,
        freezes=freezes,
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
    key = _naming_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
