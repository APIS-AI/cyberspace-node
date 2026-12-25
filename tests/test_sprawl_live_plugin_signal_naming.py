"""A plugin signal name is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_signal_naming as naming  # noqa: E402
import sprawl_live_plugin_signal_naming as live  # noqa: E402


class _Text(str):
    pass


class _Names(tuple):
    pass


_EXAMPLES = (
    "room.on_join_request",
    "room.on_message",
    "room.on_policy_change",
    "object.on_state_change",
    "object.on_position_change",
)
_EXAMPLES_TEXT = "\n".join(_EXAMPLES)
_CATALOG = "SPRAWL_PLUGIN_SIGNAL_CATALOG_V1.md"


def _row(
    *,
    signal: str = "room.on_join_request",
    example: int = 1,
) -> tuple[object, ...]:
    return (
        "plugin_signal_naming",
        signal,
        1,
        1,
        example,
        _EXAMPLES_TEXT,
        0,
        _CATALOG,
        0,
        "subscription",
        0,
        1,
        1,
    )


EXAMPLE = _row()
WAKE = _row(signal="resident.wake", example=0)
SHARD = _row(signal="shard.on_open", example=0)
DIGIT = _row(signal="room2.on_join_1", example=0)

_COLUMNS = """
    kind, signal, explicit, namespaced, example, examples,
    examples_complete, catalog, catalog_here, model, universe,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-signal-naming-")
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
        "signal": "room.on_join_request",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_signal_naming(conn, **_named(**overrides))


def _save_wake(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields = _named(signal="resident.wake")
    fields.update(overrides)
    return live.store_plugin_signal_naming(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_signal_naming
            ORDER BY signal
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except naming.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    signal: str = "room.on_join_request",
    example: bool = True,
) -> None:
    assert result["kind"] == "plugin_signal_naming"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "owns_catalog" not in result
    assert "examples_are_catalog" not in result
    assert "defines_universe" not in result
    assert "denies_model" not in result
    assert "adds_name" not in result
    assert "subscribes" not in result
    assert "freezes" not in result
    assert result["joins"] is False
    assert result["subscribed"] is False
    assert result["explicit"] is True
    assert result["namespaced"] is True
    assert result["signal"] == signal
    assert type(result["signal"]) is str
    assert result["example"] is example
    assert result["examples"] == _EXAMPLES
    assert type(result["examples"]) is tuple
    assert result["examples_complete"] is False
    assert result["catalog"] == _CATALOG
    assert type(result["catalog"]) is str
    assert result["catalog_here"] is False
    assert result["model"] == "subscription"
    assert type(result["model"]) is str
    assert result["universe"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "name-secret" not in rendered
    assert "name-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "name-secret" not in dumped
    assert "name-unstored" not in dumped
    assert "stored" not in dumped
    assert "owns_catalog" not in dumped
    assert "examples_are_catalog" not in dumped
    assert "defines_universe" not in dumped
    assert "denies_model" not in dumped
    assert "adds_name" not in dumped
    assert "subscribes" not in dumped
    assert "freezes" not in dumped
    assert "joins" not in dumped
    assert "subscribed" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped
    assert not _EXAMPLES_TEXT.endswith("\n")
    assert _EXAMPLES_TEXT in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_signal_naming

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_signal_naming = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_signal_naming = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_signal_naming

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_signal_naming = wrapped
    try:
        try:
            save(conn)
        except naming.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_signal_naming = original


def test_a_name_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [EXAMPLE]
    assert _tables(conn) == ["live_plugin_signal_naming"]
    _stays_off(_dump(conn))


def test_the_same_signal_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, owns_catalog=False, joins=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_signal_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save_wake(conn)
    _reading(other, signal="resident.wake", example=False)
    shard = live.store_plugin_signal_naming(conn, signal="shard.on_open")
    _reading(shard, signal="shard.on_open", example=False)
    assert _rows(conn) == [WAKE, EXAMPLE, SHARD]
    _stays_off(_dump(conn))


def test_the_five_examples_are_rows() -> None:
    conn = _private()
    for signal in _EXAMPLES:
        created = live.store_plugin_signal_naming(conn, signal=signal)
        _reading(created, signal=signal, example=True)
    assert _rows(conn) == [
        _row(signal="object.on_position_change"),
        _row(signal="object.on_state_change"),
        _row(signal="room.on_join_request"),
        _row(signal="room.on_message"),
        _row(signal="room.on_policy_change"),
    ]
    text = _rows(conn)[0][5]
    assert text == _EXAMPLES_TEXT
    assert not text.endswith("\n")
    assert text.count("\n") == 4


def test_a_name_the_check_accepts_is_not_stripped() -> None:
    conn = _private()
    created = live.store_plugin_signal_naming(conn, signal="room2.on_join_1")
    _reading(created, signal="room2.on_join_1", example=False)
    assert _rows(conn) == [DIGIT]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_signal_naming(
        conn,
        signal="room.on_join_request",
    )
    _reading(created)
    assert created["subscribed"] is False
    assert "owns_catalog" not in created
    assert "freezes" not in created
    assert _rows(conn) == [EXAMPLE]


def test_an_empty_signal_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "not_explicit", signal="")
    _refuses(conn, "not_explicit", signal=" ")
    _refuses(conn, "not_explicit", signal="room.on join")
    _refuses(conn, "not_explicit", signal="Room.on_join")
    _refuses(conn, "not_explicit", signal="room.on-join")
    _refuses(conn, "not_explicit", signal="room.on_Join")
    _refuses(conn, "not_explicit", signal=None)
    _refuses(conn, "not_explicit", signal=_Text("room.on_join_request"))
    _refuses(conn, "not_explicit", signal="", owns_catalog=True)
    _refuses(conn, "not_explicit", signal="name-secret.on_x")


def test_a_signal_that_is_not_two_parts_is_not_namespaced() -> None:
    conn = _private()
    _refuses(conn, "not_namespaced", signal="join")
    _refuses(conn, "not_namespaced", signal="room.on.join")
    _refuses(conn, "not_namespaced", signal=".on_join")
    _refuses(conn, "not_namespaced", signal="room.")
    _refuses(conn, "not_namespaced", signal="room.on_join.extra")
    _refuses(conn, "not_namespaced", signal=".")
    _refuses(conn, "not_namespaced", signal="join", defines_universe=True)


def test_a_flag_that_is_not_a_bool_is_checked_before_its_refusal() -> None:
    conn = _private()
    _refuses(
        conn,
        "owns_catalog",
        owns_catalog="yes",
        examples_are_catalog=True,
    )
    _refuses(conn, "catalog_elsewhere", owns_catalog=True)
    _refuses(conn, "examples_are_catalog", examples_are_catalog="yes")
    _refuses(conn, "examples_are_not_catalog", examples_are_catalog=True)
    _refuses(conn, "defines_universe", defines_universe="yes")
    _refuses(conn, "not_the_universe", defines_universe=True)
    _refuses(conn, "denies_model", denies_model="yes")
    _refuses(conn, "subscription_model", denies_model=True)
    _refuses(conn, "adds_name", adds_name="yes")
    _refuses(conn, "does_not_add", adds_name=True)
    _refuses(conn, "subscribes", subscribes="yes")
    _refuses(conn, "does_not_subscribe", subscribes=True)
    _refuses(conn, "freezes", freezes="yes")
    _refuses(conn, "does_not_freeze", freezes=True)
    _refuses(conn, "joins", joins="yes")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_or_bad_signal_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("signal"))
    _mutate(conn, lambda result: result.__setitem__("signal", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("signal", _Text("room.on_join_request")),
    )
    _mutate(conn, lambda result: result.__setitem__("signal", "room.on join"))
    _mutate(conn, lambda result: result.__setitem__("signal", "join"))
    _mutate(conn, lambda result: result.__setitem__("signal", "room."))
    _mutate(conn, lambda result: result.__setitem__("signal", "Room.on_join"))
    _mutate(conn, lambda result: result.__setitem__("signal", "room.on-join"))
    _mutate(conn, lambda result: result.__setitem__("signal", "9room.on_join"))
    assert _tables(conn) == []


def test_a_false_explicit_or_namespaced_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("explicit", False))
    _mutate(conn, lambda result: result.__setitem__("explicit", 1))
    _mutate(conn, lambda result: result.__setitem__("namespaced", False))
    _mutate(conn, lambda result: result.__setitem__("namespaced", "yes"))
    assert _tables(conn) == []


def test_a_missing_explicit_bit_records_true() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("explicit")
        result.pop("namespaced")

    created = _with(conn, dropped)
    assert "explicit" not in created
    assert "namespaced" not in created
    assert _rows(conn) == [EXAMPLE]


def test_an_example_bit_that_does_not_match_the_signal_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("example", False))
    _mutate(conn, lambda result: result.__setitem__("example", 1))
    _mutate(
        conn,
        lambda result: result.__setitem__("example", True),
        _save_wake,
    )
    assert _tables(conn) == []


def test_a_missing_example_bit_records_the_signal() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("example"))
    assert "example" not in created
    assert _rows(conn) == [EXAMPLE]
    other = _private()
    created = _with(other, lambda result: result.pop("example"), _save_wake)
    assert "example" not in created
    assert _rows(other) == [WAKE]


def test_examples_that_are_not_the_five_names_are_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("examples", list(_EXAMPLES)))
    _mutate(conn, lambda result: result.__setitem__("examples", _Names(_EXAMPLES)))
    _mutate(conn, lambda result: result.__setitem__("examples", tuple(reversed(_EXAMPLES))))
    _mutate(
        conn,
        lambda result: result.__setitem__(
            "examples",
            (_Text("room.on_join_request"),) + _EXAMPLES[1:],
        ),
    )
    _mutate(conn, lambda result: result.__setitem__("examples", ()))
    assert _tables(conn) == []


def test_missing_examples_record_the_newline_text() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("examples"))
    assert "examples" not in created
    assert _rows(conn) == [EXAMPLE]
    assert _rows(conn)[0][5] == _EXAMPLES_TEXT
    assert not str(_rows(conn)[0][5]).endswith("\n")


def test_a_complete_examples_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("examples_complete", True))
    _mutate(conn, lambda result: result.__setitem__("examples_complete", 0))
    _mutate(conn, lambda result: result.__setitem__("catalog_here", True))
    _mutate(conn, lambda result: result.__setitem__("universe", True))
    _mutate(conn, lambda result: result.__setitem__("universe", "no"))
    assert _tables(conn) == []


def test_a_missing_closed_reading_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("examples_complete")
        result.pop("catalog_here")
        result.pop("universe")
        result.pop("catalog")
        result.pop("model")

    created = _with(conn, dropped)
    assert "catalog" not in created
    assert "model" not in created
    assert _rows(conn) == [EXAMPLE]


def test_a_catalog_or_model_that_is_not_the_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("catalog", "other.md"))
    _mutate(conn, lambda result: result.__setitem__("catalog", _Text(_CATALOG)))
    _mutate(conn, lambda result: result.__setitem__("model", "universe"))
    _mutate(conn, lambda result: result.__setitem__("model", _Text("subscription")))
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_signal_naming_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_subscribe_result"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_signal_naming_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_signal_naming")),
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
        result["stored"] = _Text("name-unstored")

    created = _with(conn, named)
    assert created["stored"] == "name-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("subscribed", True))
    _mutate(conn, lambda result: result.__setitem__("owns_catalog", True))
    _mutate(conn, lambda result: result.__setitem__("examples_are_catalog", True))
    _mutate(conn, lambda result: result.__setitem__("defines_universe", True))
    _mutate(conn, lambda result: result.__setitem__("denies_model", True))
    _mutate(conn, lambda result: result.__setitem__("adds_name", True))
    _mutate(conn, lambda result: result.__setitem__("subscribes", True))
    _mutate(conn, lambda result: result.__setitem__("freezes", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("name-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["owns_catalog"] = False
        result["freezes"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["owns_catalog"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_signal_naming"
    assert _rows(conn) == [EXAMPLE]
    _stays_off(_dump(conn))


def test_a_present_accepted_bit_that_is_true_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("accepted", True))
    assert created["accepted"] is True
    assert _rows(conn) == [EXAMPLE]


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_planted_example_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(EXAMPLE)
    planted[4] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_signal_naming ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_examples_text_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(EXAMPLE)
    planted[5] = "other"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_signal_naming ({_COLUMNS})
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
        INSERT INTO live_plugin_signal_naming ({_COLUMNS})
        VALUES ({', '.join('?' for _ in EXAMPLE)})
        """,
        EXAMPLE,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(EXAMPLE)
    planted[11] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_signal_naming ({_COLUMNS})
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
        conn.execute("UPDATE live_plugin_signal_naming SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_signal_naming")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_signal_naming(conn, "room.on_join_request")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
