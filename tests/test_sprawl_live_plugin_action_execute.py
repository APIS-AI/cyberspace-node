"""A plugin action execute is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_action_execute as execute  # noqa: E402
import sprawl_live_plugin_action_execute as live  # noqa: E402


class _Text(str):
    pass


class _Map(dict):
    pass


class _Keys(tuple):
    pass


def _row(
    *,
    action_id: str = "room.deny_join",
    target_keys: str = "room_id",
) -> tuple[object, ...]:
    return (
        "plugin_action_execute",
        action_id,
        target_keys,
        1,
        1,
        1,
        0,
        0,
        1,
        1,
    )


DENY = _row()
ALLOW = _row(action_id="room.allow_join")
CUSTOM = _row(action_id="room.custom", target_keys="object_id")
WIDE = _row(target_keys="join_request_id\nroom_id")
QUIET = _row(action_id="door.shut", target_keys="object_id")

_COLUMNS = """
    kind, action_id, target_keys, arguments_present, async_allowed,
    correlated, executed, final, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-action-execute-")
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


def _named(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "action_id": "room.deny_join",
        "target": {"room_id": "exec-secret"},
        "arguments": {
            "join_request_id": "exec-unstored",
            "reason": "denied by executable bouncer",
        },
        "request_id": "exec-request",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_action_execute(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_action_execute
            ORDER BY action_id, target_keys
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except execute.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    action_id: str = "room.deny_join",
    target_keys: tuple[str, ...] = ("room_id",),
) -> None:
    assert result["kind"] == "plugin_action_execute"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "may_be_async" not in result
    assert "assumes_final" not in result
    assert "executes" not in result
    assert "stores" not in result
    assert "request_id" not in result
    assert result["joins"] is False
    assert result["executed"] is False
    assert result["final"] is False
    assert result["async_allowed"] is True
    assert result["correlated"] is True
    assert result["arguments_present"] is True
    assert result["action_id"] == action_id
    assert type(result["action_id"]) is str
    assert result["target_keys"] == target_keys
    assert type(result["target_keys"]) is tuple
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "exec-secret" not in rendered
    assert "exec-unstored" not in rendered
    assert "exec-request" not in rendered
    assert "denied by executable bouncer" not in rendered


def _stays_off(dumped: str) -> None:
    assert "exec-secret" not in dumped
    assert "exec-unstored" not in dumped
    assert "exec-request" not in dumped
    assert "denied by executable bouncer" not in dumped
    assert "may_be_async" not in dumped
    assert "assumes_final" not in dumped
    assert "executes" not in dumped
    assert "joins" not in dumped
    assert "stores" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_action_execute

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_action_execute = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_action_execute = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_action_execute

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_action_execute = wrapped
    try:
        try:
            save(conn)
        except execute.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_action_execute = original


def test_an_execute_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [DENY]
    assert _tables(conn) == ["live_plugin_action_execute"]
    _stays_off(_dump(conn))


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, request_id=" ", arguments={"note": "exec-unstored"})
    _reading(again)
    assert again["correlated"] is True
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _stays_off(_dump(conn))


def test_another_action_and_another_key_set_are_other_rows() -> None:
    conn = _private()
    _save(conn)
    allow = _save(conn, action_id="room.allow_join")
    _reading(allow, action_id="room.allow_join")
    wide = _save(
        conn,
        target={
            "join_request_id": "exec-secret",
            "room_id": "exec-secret",
        },
    )
    _reading(wide, target_keys=("join_request_id", "room_id"))
    custom = live.store_plugin_action_execute(
        conn,
        action_id="room.custom",
        target={"object_id": "exec-secret"},
        arguments={},
        request_id="exec-request",
    )
    _reading(custom, action_id="room.custom", target_keys=("object_id",))
    quiet = live.store_plugin_action_execute(
        conn,
        action_id="door.shut",
        target={"object_id": "exec-secret"},
        arguments={},
        request_id=" ",
    )
    _reading(quiet, action_id="door.shut", target_keys=("object_id",))
    assert quiet["arguments_present"] is True
    assert quiet["correlated"] is True
    assert _rows(conn) == [QUIET, ALLOW, CUSTOM, WIDE, DENY]
    _stays_off(_dump(conn))


def test_one_key_has_no_newline() -> None:
    conn = _private()
    _save(conn)
    assert _rows(conn) == [DENY]
    assert _rows(conn)[0][2] == "room_id"
    assert "\n" not in _rows(conn)[0][2]


def test_a_key_the_check_accepts_is_not_cataloged_away() -> None:
    conn = _private()
    created = live.store_plugin_action_execute(
        conn,
        action_id="plugin-2",
        target={"plugin_balance": "exec-secret"},
        arguments={"n": 1},
        request_id="exec-request",
    )
    _reading(created, action_id="plugin-2", target_keys=("plugin_balance",))
    assert _rows(conn) == [_row(action_id="plugin-2", target_keys="plugin_balance")]
    _stays_off(_dump(conn))


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_action_execute(
        conn,
        action_id="room.deny_join",
        target={"room_id": "exec-secret"},
        arguments={},
        request_id="exec-request",
    )
    _reading(created)
    assert "may_be_async" not in created
    assert "assumes_final" not in created
    assert "executes" not in created
    assert "stores" not in created
    assert _rows(conn) == [DENY]


def test_an_empty_action_id_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "action_id_missing", action_id="", target=None)
    _refuses(conn, "action_id_missing", action_id=None, arguments=None)
    _refuses(conn, "action_id_missing", action_id=_Text("room.deny_join"))
    _refuses(conn, "action_id_missing", action_id="", request_id="")


def test_a_missing_target_is_next() -> None:
    conn = _private()
    _refuses(conn, "target_missing", target=None, arguments=None)
    _refuses(conn, "bad_target", target={})
    _refuses(conn, "bad_target", target=[])
    _refuses(conn, "bad_target", target=_Map({"room_id": "exec-secret"}))
    _refuses(conn, "bad_target", target={"room_id": ""})
    _refuses(conn, "bad_target", target={"room_id": 1})
    _refuses(conn, "bad_target", target={"": "exec-secret"})
    _refuses(conn, "bad_target", target={1: "exec-secret"})
    _refuses(conn, "bad_target", target={_Text("room_id"): "exec-secret"})
    _refuses(
        conn,
        "bad_target",
        target={"room_id": _Text("exec-secret")},
    )


def test_the_arguments_and_the_request_are_checked_next() -> None:
    conn = _private()
    _refuses(conn, "arguments_missing", arguments=None)
    _refuses(conn, "bad_arguments", arguments=[])
    _refuses(conn, "bad_arguments", arguments=_Map())
    _refuses(conn, "bad_arguments", arguments="reason")
    _refuses(conn, "not_correlated", request_id="")
    _refuses(conn, "not_correlated", request_id=None)
    _refuses(conn, "not_correlated", request_id=_Text("exec-request"))


def test_a_flag_that_is_not_a_bool_is_checked_before_its_refusal() -> None:
    conn = _private()
    _refuses(conn, "may_be_async", may_be_async="yes", assumes_final=True)
    _refuses(conn, "must_be_sync", may_be_async=False)
    _refuses(conn, "assumes_final", assumes_final="yes", executes=True)
    _refuses(conn, "not_final", assumes_final=True)
    _refuses(conn, "executes", executes="yes")
    _refuses(conn, "does_not_execute", executes=True)
    _refuses(conn, "joins", joins="yes")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "stores", stores="yes")
    _refuses(conn, "does_not_store", stores=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_or_bad_action_id_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("action_id"))
    _mutate(conn, lambda result: result.__setitem__("action_id", ""))
    _mutate(conn, lambda result: result.__setitem__("action_id", _Text("room.deny_join")))
    _mutate(conn, lambda result: result.__setitem__("action_id", 1))
    assert _tables(conn) == []


def test_a_bad_target_keys_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("target_keys"))
    _mutate(conn, lambda result: result.__setitem__("target_keys", "room_id"))
    _mutate(conn, lambda result: result.__setitem__("target_keys", ()))
    _mutate(conn, lambda result: result.__setitem__("target_keys", _Keys(("room_id",))))
    _mutate(
        conn,
        lambda result: result.__setitem__("target_keys", ("room_id", "join_request_id")),
    )
    _mutate(conn, lambda result: result.__setitem__("target_keys", ("",)))
    _mutate(conn, lambda result: result.__setitem__("target_keys", (1,)))
    _mutate(conn, lambda result: result.__setitem__("target_keys", (_Text("room_id"),)))
    _mutate(conn, lambda result: result.__setitem__("target_keys", (_Text("other"),)))
    assert _tables(conn) == []


def test_a_true_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("arguments_present", False))
    _mutate(conn, lambda result: result.__setitem__("arguments_present", 1))
    _mutate(conn, lambda result: result.__setitem__("arguments_present", _Text("yes")))
    _mutate(conn, lambda result: result.__setitem__("async_allowed", False))
    _mutate(conn, lambda result: result.__setitem__("async_allowed", "yes"))
    _mutate(conn, lambda result: result.__setitem__("correlated", False))
    _mutate(conn, lambda result: result.__setitem__("correlated", 1))
    assert _tables(conn) == []


def test_a_false_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("executed", True))
    _mutate(conn, lambda result: result.__setitem__("executed", 0))
    _mutate(conn, lambda result: result.__setitem__("executed", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("final", True))
    _mutate(conn, lambda result: result.__setitem__("final", "no"))
    assert _tables(conn) == []


def test_a_missing_bit_records_the_row_default() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("arguments_present")
        result.pop("async_allowed")
        result.pop("correlated")
        result.pop("executed")
        result.pop("final")

    created = _with(conn, dropped)
    assert "arguments_present" not in created
    assert "async_allowed" not in created
    assert "correlated" not in created
    assert "executed" not in created
    assert "final" not in created
    assert _rows(conn) == [DENY]


def test_a_kind_that_is_not_plugin_action_execute_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_inspect"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_action_execute_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_action_execute")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_kind_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [DENY]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_missing_readable_bit_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [DENY]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("exec-unstored")

    created = _with(conn, named)
    assert created["stored"] == "exec-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("may_be_async", True))
    _mutate(conn, lambda result: result.__setitem__("assumes_final", True))
    _mutate(conn, lambda result: result.__setitem__("executes", True))
    _mutate(conn, lambda result: result.__setitem__("stores", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("exec-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["may_be_async"] = False
        result["assumes_final"] = False
        result["executes"] = False
        result["stores"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["executes"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_action_execute"
    assert _rows(conn) == [DENY]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("joins")
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")

    created = _with(conn, dropped)
    assert "joins" not in created
    assert "stored" not in created
    assert _rows(conn) == [DENY]


def test_a_present_accepted_bit_that_is_true_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("accepted", True))
    assert created["accepted"] is True
    assert _rows(conn) == [DENY]


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", 1))
    assert _tables(conn) == []


def test_a_different_executed_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("executed", True))
    assert _dump(conn) == before
    assert _rows(conn) == [DENY]


def test_a_planted_final_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(DENY)
    planted[7] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_execute ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_arguments_present_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(DENY)
    planted[3] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_execute ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_async_allowed_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(DENY)
    planted[4] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_execute ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_correlated_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(DENY)
    planted[5] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_execute ({_COLUMNS})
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
        INSERT INTO live_plugin_action_execute ({_COLUMNS})
        VALUES ({', '.join('?' for _ in DENY)})
        """,
        DENY,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(DENY)
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_action_execute ({_COLUMNS})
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
        conn.execute("UPDATE live_plugin_action_execute SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_action_execute")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_action_execute(conn, "room.deny_join")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
