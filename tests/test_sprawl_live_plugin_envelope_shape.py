"""A plugin envelope shape is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_envelope_shape as shape  # noqa: E402
import sprawl_live_plugin_envelope_shape as live  # noqa: E402


class _Text(str):
    pass


class _Map(dict):
    pass


def _row(
    *,
    form: str = "request",
    envelope_type: str = "request",
    op: str = "inspect",
    error_code: str = "",
    params_present: int = 1,
    result_present: int = 0,
) -> tuple[object, ...]:
    return (
        "plugin_envelope_shape",
        form,
        envelope_type,
        op,
        error_code,
        params_present,
        result_present,
        1,
        1,
        1,
    )


REQUEST = _row()
SUCCESS = _row(
    form="success",
    envelope_type="response",
    op="",
    params_present=0,
    result_present=1,
)
ERROR = _row(
    form="error",
    envelope_type="response",
    op="",
    error_code="denied",
    params_present=0,
    result_present=0,
)

_COLUMNS = """
    kind, form, envelope_type, op, error_code, params_present, result_present,
    correlated, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-envelope-shape-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
    ]


def _request(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "envelope_type": "request",
        "request_id": "shape-secret",
        "op": "inspect",
        "params": {"note": "shape-secret"},
    }
    fields.update(overrides)
    return fields


def _success(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "envelope_type": "response",
        "request_id": "shape-secret",
        "ok": True,
        "result": {"seen": True},
    }
    fields.update(overrides)
    return fields


def _error(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "envelope_type": "response",
        "request_id": "shape-secret",
        "ok": False,
        "error_code": "denied",
        "error_message": "shape-secret",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_envelope_shape(conn, **_request(**overrides))


def _save_success(
    conn: sqlite3.Connection,
    **overrides: object,
) -> dict[str, object]:
    return live.store_plugin_envelope_shape(conn, **_success(**overrides))


def _save_error(
    conn: sqlite3.Connection,
    **overrides: object,
) -> dict[str, object]:
    return live.store_plugin_envelope_shape(conn, **_error(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_envelope_shape
            ORDER BY form
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except shape.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    form: str = "request",
    envelope_type: str = "request",
    op: str = "inspect",
    error_code: str = "",
    params_present: bool = True,
    result_present: bool = False,
) -> None:
    assert result["kind"] == "plugin_envelope_shape"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "sends" not in result
    assert "stores_body" not in result
    assert "request_id" not in result
    assert "params" not in result
    assert "result" not in result
    assert "error_message" not in result
    assert result["form"] == form
    assert type(result["form"]) is str
    assert result["envelope_type"] == envelope_type
    assert type(result["envelope_type"]) is str
    assert result["op"] == op
    assert type(result["op"]) is str
    assert result["error_code"] == error_code
    assert type(result["error_code"]) is str
    assert result["params_present"] is params_present
    assert result["result_present"] is result_present
    assert result["correlated"] is True
    assert result["sent"] is False
    assert result["joins"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "shape-secret" not in rendered
    assert "shape-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "shape-secret" not in dumped
    assert "shape-unstored" not in dumped
    assert "stored" not in dumped
    assert "sends" not in dumped
    assert "stores_body" not in dumped
    assert "request_id" not in dumped
    assert "error_message" not in dumped
    assert "joins" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_envelope_shape

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_envelope_shape = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_envelope_shape = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_envelope_shape

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_envelope_shape = wrapped
    try:
        try:
            save(conn)
        except shape.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_envelope_shape = original


def test_a_shape_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [REQUEST]
    assert _tables(conn) == ["live_plugin_envelope_shape"]
    _stays_off(_dump(conn))


def test_the_same_form_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, request_id="req-other", sends=False, joins=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_form_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save_success(conn)
    _reading(
        other,
        form="success",
        envelope_type="response",
        op="",
        params_present=False,
        result_present=True,
    )
    failed = _save_error(conn)
    _reading(
        failed,
        form="error",
        envelope_type="response",
        op="",
        error_code="denied",
        params_present=False,
        result_present=False,
    )
    assert _rows(conn) == [ERROR, REQUEST, SUCCESS]
    _stays_off(_dump(conn))


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_envelope_shape(
        conn,
        envelope_type="request",
        request_id="shape-secret",
        op="inspect",
        params={"note": "shape-secret"},
    )
    _reading(created)
    assert created["sent"] is False
    assert created["joins"] is False
    assert "sends" not in created
    assert _rows(conn) == [REQUEST]


def test_an_event_is_not_this_shape() -> None:
    conn = _private()
    _refuses(conn, "not_this_shape", envelope_type="event", request_id="")
    _refuses(conn, "not_this_shape", envelope_type=_Text("event"))


def test_a_bad_type_is_checked_before_the_request_id() -> None:
    conn = _private()
    _refuses(conn, "bad_type", envelope_type="", request_id="")
    _refuses(conn, "bad_type", envelope_type="notice", request_id="")
    _refuses(conn, "bad_type", envelope_type=_Text("request"))


def test_an_empty_request_id_is_checked_before_the_op() -> None:
    conn = _private()
    _refuses(conn, "request_id_missing", request_id="", op="")
    _refuses(conn, "request_id_missing", request_id=_Text("req-1"))


def test_a_request_that_is_not_one_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "op_missing", op="")
    _refuses(conn, "op_missing", op=_Text("inspect"))
    _refuses(conn, "params_missing", params=None)
    _refuses(conn, "params", params=[])
    _refuses(conn, "params", params=_Map())
    _refuses(conn, "not_a_response", ok=False)
    _refuses(conn, "not_a_response", ok=True)
    _refuses(conn, "not_a_response", result={})
    _refuses(conn, "not_a_response", error_code="denied")
    _refuses(conn, "not_a_response", error_message="no")


def test_a_response_that_is_not_one_writes_nothing() -> None:
    conn = _private()
    _refuses(
        conn,
        "not_a_request",
        envelope_type="response",
        op="inspect",
        params=None,
    )
    _refuses(conn, "not_a_request", envelope_type="response", op="", params={"id": 1})
    _refuses(conn, "ok_missing", envelope_type="response", op="", params=None)
    _refuses(
        conn,
        "ok",
        envelope_type="response",
        op="",
        params=None,
        ok="yes",
    )
    _refuses(
        conn,
        "error_on_success",
        envelope_type="response",
        op="",
        params=None,
        ok=True,
        result={},
        error_code="denied",
    )
    _refuses(
        conn,
        "error_on_success",
        envelope_type="response",
        op="",
        params=None,
        ok=True,
        result={},
        error_message="no",
    )
    _refuses(
        conn,
        "result_missing",
        envelope_type="response",
        op="",
        params=None,
        ok=True,
        result=None,
    )
    _refuses(
        conn,
        "result",
        envelope_type="response",
        op="",
        params=None,
        ok=True,
        result=[],
    )
    _refuses(
        conn,
        "result",
        envelope_type="response",
        op="",
        params=None,
        ok=True,
        result=_Map(),
    )
    _refuses(
        conn,
        "result_on_error",
        envelope_type="response",
        op="",
        params=None,
        ok=False,
        result={},
        error_code="denied",
        error_message="no",
    )
    _refuses(
        conn,
        "error_code_missing",
        envelope_type="response",
        op="",
        params=None,
        ok=False,
        error_code="",
        error_message="no",
    )
    _refuses(
        conn,
        "error_code_missing",
        envelope_type="response",
        op="",
        params=None,
        ok=False,
        error_code=_Text("denied"),
        error_message="no",
    )
    _refuses(
        conn,
        "error_message_missing",
        envelope_type="response",
        op="",
        params=None,
        ok=False,
        error_code="denied",
        error_message="",
    )
    _refuses(
        conn,
        "error_message_missing",
        envelope_type="response",
        op="",
        params=None,
        ok=False,
        error_code="denied",
        error_message=_Text("no"),
    )


def test_a_send_or_a_stored_body_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "sends", sends="no")
    _refuses(conn, "does_not_send", sends=True)
    _refuses(conn, "stores_body", stores_body="no")
    _refuses(conn, "does_not_store", stores_body=True)
    _refuses(conn, "joins", joins="no")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "holds_sol", holds_sol="no")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="no")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="no")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_fixed_field_records_the_defaults() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for name in (
            "kind",
            "readable",
            "stored",
            "accepted",
            "params_present",
            "result_present",
            "correlated",
            "sent",
            "joins",
            "holds_sol",
            "writes_balance",
            "routes_sol",
        ):
            result.pop(name, None)

    created = _with(conn, drop)
    assert "kind" not in created
    assert "params_present" not in created
    assert _rows(conn) == [REQUEST]


def test_a_true_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def mark(result: dict[str, object]) -> None:
        result["accepted"] = True

    created = _with(conn, mark)
    assert created["accepted"] is True
    assert _rows(conn) == [REQUEST]


def test_a_missing_form_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("form"))
    assert _tables(conn) == []


def test_a_returned_form_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("form", ""))
    _mutate(conn, lambda result: result.__setitem__("form", "event"))
    _mutate(conn, lambda result: result.__setitem__("form", _Text("request")))
    assert _tables(conn) == []


def test_a_returned_pair_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("envelope_type"))
    _mutate(conn, lambda result: result.__setitem__("envelope_type", ""))
    _mutate(conn, lambda result: result.__setitem__("envelope_type", "response"))
    _mutate(
        conn,
        lambda result: result.__setitem__("envelope_type", _Text("request")),
    )
    _mutate(conn, lambda result: result.pop("op"))
    _mutate(conn, lambda result: result.__setitem__("op", ""))
    _mutate(conn, lambda result: result.__setitem__("op", _Text("inspect")))
    _mutate(conn, lambda result: result.pop("error_code"))
    _mutate(conn, lambda result: result.__setitem__("error_code", "denied"))
    _mutate(
        conn,
        lambda result: result.__setitem__("error_code", _Text("")),
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("op", "inspect"),
        _save_success,
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("error_code", ""),
        _save_error,
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("error_code", "busy"),
        _save_success,
    )
    assert _tables(conn) == []


def test_a_present_bit_that_does_not_match_the_form_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("params_present", False))
    _mutate(conn, lambda result: result.__setitem__("params_present", 1))
    _mutate(conn, lambda result: result.__setitem__("result_present", True))
    _mutate(
        conn,
        lambda result: result.__setitem__("params_present", True),
        _save_success,
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("result_present", False),
        _save_success,
    )
    _mutate(conn, lambda result: result.__setitem__("correlated", False))
    _mutate(conn, lambda result: result.__setitem__("correlated", 1))
    _mutate(conn, lambda result: result.__setitem__("correlated", _Text("yes")))
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_envelope_shape_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_bridge"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_envelope_shape_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_envelope_shape")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("shape-unstored")

    created = _with(conn, named)
    assert created["stored"] == "shape-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("sent", True))
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("sends", True))
    _mutate(conn, lambda result: result.__setitem__("request_id", "shape-secret"))
    _mutate(conn, lambda result: result.__setitem__("params", {"note": "shape-secret"}))
    _mutate(conn, lambda result: result.__setitem__("result", {"seen": True}))
    _mutate(conn, lambda result: result.__setitem__("error_message", "shape-secret"))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("shape-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    assert _tables(conn) == []


def test_a_false_sends_bit_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["sends"] = False

    created = _with(conn, marked)
    assert created["sends"] is False
    assert created["kind"] == "plugin_envelope_shape"
    assert _rows(conn) == [REQUEST]
    _stays_off(_dump(conn))


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["request_id"] = False
        result["params"] = False
        result["result"] = False
        result["error_message"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["request_id"] is False
    assert created["fee"] is False
    assert _rows(conn) == [REQUEST]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_different_op_for_the_same_form_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        _save(conn, op="look")
    except shape.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [REQUEST]


def test_a_different_error_code_for_the_same_form_leaves_the_row() -> None:
    conn = _private()
    _save_error(conn)
    before = _dump(conn)
    try:
        _save_error(conn, error_code="busy", error_message="later")
    except shape.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [ERROR]


def test_a_planted_different_op_leaves_the_row() -> None:
    conn = _private()
    planted = list(REQUEST)
    planted[3] = "look"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_envelope_shape ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_envelope_shape ({_COLUMNS})
        VALUES ({', '.join('?' for _ in REQUEST)})
        """,
        REQUEST,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_envelope_type_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(REQUEST)
    planted[2] = "response"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_envelope_shape ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(REQUEST)
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_envelope_shape ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_envelope_shape SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_envelope_shape")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
