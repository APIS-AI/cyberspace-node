"""Store one live plugin envelope shape after the check accepts it.

The node runtime reaches this store through sprawl_live_records.
A plugin envelope shape is written only after check_plugin_envelope_shape
accepts it.
This module does not copy those rules.
The check returns kind plugin_envelope_shape, readable true, and stored false.
It does not return an accepted bit.
A missing accepted bit still records the row.
The accepted bit on the row is true.
Kind, readable, and stored follow the plugin bridge row.
A missing kind still records the row.
A plain kind of plugin_envelope_shape is the same row.
A kind that is not plugin_envelope_shape is history_rewrite.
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
The request id, the params, the result, and the error message are not kept.
This store does not add those columns.
One reading is one form.
The forms are request, success, and error.
A request has envelope_type request, a non-empty op, params_present true,
result_present false, and error_code empty.
A success has envelope_type response, op empty, params_present false,
result_present true, and error_code empty.
An error has envelope_type response, op empty, params_present false,
result_present false, and a non-empty error_code.
correlated is true on every row.
An event is not this shape.
It stays in sprawl_plugin_envelope.py.
This store does not call that module.
The check does not send the envelope and does not join.
The row records kind, form, envelope_type, op, error_code, params_present,
result_present, and correlated, plus the accepted bit and that the row is
readable.
The bools are integers.
op and error_code are text and may be empty.
Uniqueness is form.
The same form does not write again.
Another form is another row.
form is never NULL.
envelope_type, op, and error_code stay on the row and are not the key.
A different envelope_type, op, or error_code for the same form is
history_rewrite and leaves the row.
A missing form, an empty form, or a form whose type is not str is
history_rewrite.
A returned form that is not request, success, or error is history_rewrite.
A string subclass of a form is history_rewrite.
A missing envelope_type, an empty envelope_type, or an envelope_type whose
type is not str is history_rewrite.
A returned envelope_type that is not the pair for that form is
history_rewrite.
request pairs with request.
success and error pair with response.
A string subclass of an envelope_type is history_rewrite.
A missing op, or an op whose type is not str, is history_rewrite.
An empty op is valid on success and on error.
A non-empty op on success or error is history_rewrite.
An empty op on request is history_rewrite.
A string subclass of an op is history_rewrite.
A missing error_code, or an error_code whose type is not str, is
history_rewrite.
An empty error_code is valid on request and on success.
A non-empty error_code on request or success is history_rewrite.
An empty error_code on error is history_rewrite.
A string subclass of an error_code is history_rewrite.
params_present missing records as true on request and false otherwise.
result_present missing records as true on success and false otherwise.
A present bit that does not match the form, or that is not a bool, is
history_rewrite.
correlated missing records as true.
False, or a value that is not a bool, is history_rewrite.
The check uses type is str and type is dict.
A string subclass is not a string.
A dict subclass is not a dict.
Those refusals write nothing.
The store does not add a stricter input rule.
The store keeps the check's defaults: op empty, params None, ok None,
result None, error_code empty, error_message empty, sends false,
stores_body false, joins false, holds_sol false, writes_balance false,
and routes_sol false.
envelope_type and request_id have no defaults.
The store passes them through.
sent, joins, sends, stores_body, holds_sol, writes_balance, routes_sol,
stored, request_id, params, result, and error_message stay off the row.
The check returns sent, joins, holds_sol, writes_balance, routes_sol, and
stored false on an accepted reading.
It does not return sends, stores_body, request_id, params, result, or
error_message.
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
It does not send the envelope and does not join.
It does not store a private key.
The claim is readable.
The check keeps no balance.
This store does not hold SOL.
"""

from __future__ import annotations

import sqlite3

from sprawl_plugin_envelope_shape import (
    ObservationError,
    check_plugin_envelope_shape,
)

_TABLE = "live_plugin_envelope_shape"
_KIND = "plugin_envelope_shape"
_FORMS = frozenset({"request", "success", "error"})
_PAIRS = {
    "request": "request",
    "success": "response",
    "error": "response",
}
_OFF = (
    "sent",
    "joins",
    "sends",
    "stores_body",
    "holds_sol",
    "writes_balance",
    "routes_sol",
    "request_id",
    "params",
    "result",
    "error_message",
    "balance",
    "internal_economy",
    "plugin_object_semantics",
    "fee",
)

_CREATE = """
CREATE TABLE IF NOT EXISTS live_plugin_envelope_shape (
    kind TEXT NOT NULL,
    form TEXT NOT NULL,
    envelope_type TEXT NOT NULL,
    op TEXT NOT NULL,
    error_code TEXT NOT NULL,
    params_present INTEGER NOT NULL,
    result_present INTEGER NOT NULL,
    correlated INTEGER NOT NULL,
    accepted INTEGER NOT NULL,
    readable INTEGER NOT NULL,
    PRIMARY KEY (form)
)
"""

_INSERT = """
INSERT INTO live_plugin_envelope_shape (
    kind,
    form,
    envelope_type,
    op,
    error_code,
    params_present,
    result_present,
    correlated,
    accepted,
    readable
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

_READ = """
SELECT
    kind,
    form,
    envelope_type,
    op,
    error_code,
    params_present,
    result_present,
    correlated,
    accepted,
    readable
FROM live_plugin_envelope_shape
WHERE form = ?
"""


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Create the live_plugin_envelope_shape table and no other table."""
    conn.execute(_CREATE)
    _ensure_trigger(
        conn,
        "live_plugin_envelope_shape_no_update",
        """
        CREATE TRIGGER live_plugin_envelope_shape_no_update
        BEFORE UPDATE ON live_plugin_envelope_shape
        BEGIN
            SELECT RAISE(ABORT, 'append_only');
        END
        """,
    )
    _ensure_trigger(
        conn,
        "live_plugin_envelope_shape_no_delete",
        """
        CREATE TRIGGER live_plugin_envelope_shape_no_delete
        BEFORE DELETE ON live_plugin_envelope_shape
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


def _form(accepted: dict[str, object]) -> str:
    if "form" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["form"]
    if type(value) is not str or value not in _FORMS:
        raise ObservationError("history_rewrite")
    return value


def _envelope_type(accepted: dict[str, object], form: str) -> str:
    if "envelope_type" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["envelope_type"]
    if type(value) is not str or value == "" or value != _PAIRS[form]:
        raise ObservationError("history_rewrite")
    return value


def _op(accepted: dict[str, object], form: str) -> str:
    if "op" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["op"]
    if type(value) is not str:
        raise ObservationError("history_rewrite")
    if form == "request":
        if value == "":
            raise ObservationError("history_rewrite")
    elif value != "":
        raise ObservationError("history_rewrite")
    return value


def _error_code(accepted: dict[str, object], form: str) -> str:
    if "error_code" not in accepted:
        raise ObservationError("history_rewrite")
    value = accepted["error_code"]
    if type(value) is not str:
        raise ObservationError("history_rewrite")
    if form == "error":
        if value == "":
            raise ObservationError("history_rewrite")
    elif value != "":
        raise ObservationError("history_rewrite")
    return value


def _match_bit(accepted: dict[str, object], field: str, expected: bool) -> int:
    if field not in accepted:
        return 1 if expected else 0
    value = accepted[field]
    if type(value) is not bool or value is not expected:
        raise ObservationError("history_rewrite")
    return 1 if expected else 0


def _correlated(accepted: dict[str, object]) -> int:
    if "correlated" not in accepted:
        return 1
    value = accepted["correlated"]
    if type(value) is not bool or value is not True:
        raise ObservationError("history_rewrite")
    return 1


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


def _shape_key(accepted: dict[str, object]) -> tuple[object, ...]:
    form = _form(accepted)
    return (
        _row_kind(accepted),
        form,
        _envelope_type(accepted, form),
        _op(accepted, form),
        _error_code(accepted, form),
        _match_bit(accepted, "params_present", form == "request"),
        _match_bit(accepted, "result_present", form == "success"),
        _correlated(accepted),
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


def store_plugin_envelope_shape(
    conn: sqlite3.Connection,
    *,
    envelope_type: object,
    request_id: object,
    op: object = "",
    params: object = None,
    ok: object = None,
    result: object = None,
    error_code: object = "",
    error_message: object = "",
    sends: object = False,
    stores_body: object = False,
    joins: object = False,
    holds_sol: object = False,
    writes_balance: object = False,
    routes_sol: object = False,
) -> dict[str, object]:
    """Store one accepted reading. The same form does not write again."""
    accepted = check_plugin_envelope_shape(
        envelope_type=envelope_type,
        request_id=request_id,
        op=op,
        params=params,
        ok=ok,
        result=result,
        error_code=error_code,
        error_message=error_message,
        sends=sends,
        stores_body=stores_body,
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
    key = _shape_key(accepted)
    stored = _fetch(conn, key)
    if stored is not None:
        if _same(stored, key):
            return accepted
        raise ObservationError("history_rewrite")
    ensure_schema(conn)
    conn.execute(_INSERT, key)
    return accepted
