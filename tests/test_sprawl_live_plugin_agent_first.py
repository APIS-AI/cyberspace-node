"""A plugin agent-first reading is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_agent_first as agent_first  # noqa: E402
import sprawl_live_plugin_agent_first as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    human_ui: str = "derived",
) -> tuple[object, ...]:
    return (
        "plugin_agent_first",
        plugin_id,
        1,
        1,
        1,
        1,
        1,
        1,
        human_ui,
        0,
        0,
        0,
        1,
        1,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door", human_ui="none")
SIGN = _row(plugin_id="plugin-sign", human_ui="none")

_COLUMNS = """
    kind, plugin_id, machine_readable, schemas_inspectable,
    permissions_explicit, parameter_types_explicit, visibility_explicit,
    availability_explicit, human_ui, scrapes_html, hidden_verb, ui_first,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-agent-first-")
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


def _fields(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-lamp",
        "machine_readable": True,
        "schemas_inspectable": True,
        "permissions_explicit": True,
        "parameter_types_explicit": True,
        "visibility_explicit": True,
        "availability_explicit": True,
        "human_ui": "derived",
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_agent_first(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_agent_first
            ORDER BY plugin_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except agent_first.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
    human_ui: str = "derived",
) -> None:
    assert result["kind"] == "plugin_agent_first"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["machine_readable"] is True
    assert result["schemas_inspectable"] is True
    assert result["permissions_explicit"] is True
    assert result["parameter_types_explicit"] is True
    assert result["visibility_explicit"] is True
    assert result["availability_explicit"] is True
    assert result["human_ui"] == human_ui
    assert type(result["human_ui"]) is str
    assert result["scrapes_html"] is False
    assert result["hidden_verb"] is False
    assert result["ui_first"] is False
    assert result["grants"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "agent-secret" not in rendered
    assert "agent-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "agent-secret" not in dumped
    assert "agent-unstored" not in dumped
    assert "stored" not in dumped
    assert "grants" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "joins" not in dumped
    assert "installs" not in dumped
    assert "balance" not in dumped
    assert "fee" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_plugin_agent_first

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_agent_first = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_agent_first = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_agent_first

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_agent_first = wrapped
    try:
        try:
            _store(conn, **overrides)
        except agent_first.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_agent_first = original


def test_an_agent_first_reading_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_agent_first"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, grants=False, joins=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, plugin_id="plugin-door", human_ui="none")
    _reading(other, plugin_id="plugin-door", human_ui="none")
    quiet = _store(conn, plugin_id="plugin-sign", human_ui="none")
    _reading(quiet, plugin_id="plugin-sign", human_ui="none")
    assert _rows(conn) == [DOOR, ROW, SIGN]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_agent_first(
        conn,
        plugin_id="plugin-lamp",
        machine_readable=True,
        schemas_inspectable=True,
        permissions_explicit=True,
        parameter_types_explicit=True,
        visibility_explicit=True,
        availability_explicit=True,
        human_ui="derived",
    )
    _reading(created)
    assert created["scrapes_html"] is False
    assert created["hidden_verb"] is False
    assert created["ui_first"] is False
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_before_the_human_ui() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", human_ui="html")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_a_bad_human_ui_is_checked_before_the_bools() -> None:
    conn = _private()
    _refuses(conn, "bad_ui", human_ui="", machine_readable=False)
    _refuses(conn, "bad_ui", human_ui=_Text("derived"))
    _refuses(conn, "bad_ui", human_ui="panel")
    _refuses(conn, "scrapes_html", human_ui="html")
    _refuses(conn, "scrapes_html", human_ui="scrape")
    _refuses(conn, "hidden_verb", human_ui="hidden")
    _refuses(conn, "ui_first", human_ui="source")


def test_a_required_bool_that_is_false_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "machine_readable", machine_readable="yes")
    _refuses(conn, "not_machine_readable", machine_readable=False)
    _refuses(conn, "schemas_hidden", schemas_inspectable=False)
    _refuses(conn, "permissions_hidden", permissions_explicit=False)
    _refuses(conn, "types_hidden", parameter_types_explicit=False)
    _refuses(conn, "visibility_hidden", visibility_explicit=False)
    _refuses(conn, "availability_hidden", availability_explicit=False)


def test_a_scrape_or_a_grant_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "scrapes_html", scrapes_html=True)
    _refuses(conn, "hidden_verb", hidden_verb=True)
    _refuses(conn, "ui_first", ui_first=True)
    _refuses(conn, "does_not_grant", grants=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "grants", grants="no")


def test_a_missing_fixed_field_records_the_defaults() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for field in (
            "kind",
            "readable",
            "stored",
            "machine_readable",
            "schemas_inspectable",
            "permissions_explicit",
            "parameter_types_explicit",
            "visibility_explicit",
            "availability_explicit",
            "scrapes_html",
            "hidden_verb",
            "ui_first",
            "accepted",
            "grants",
            "joins",
            "installs",
            "holds_sol",
            "writes_balance",
            "routes_sol",
        ):
            result.pop(field, None)

    created = _with(conn, drop)
    _reading(created)
    assert _rows(conn) == [ROW]


def test_a_missing_human_ui_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("human_ui")

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_missing_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("plugin_id")

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_returned_human_ui_that_is_not_plain_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("human_ui", ""))
    _mutate(conn, lambda result: result.__setitem__("human_ui", _Text("derived")))
    _mutate(conn, lambda result: result.__setitem__("human_ui", "html"))
    _mutate(conn, lambda result: result.__setitem__("human_ui", "scrape"))
    _mutate(conn, lambda result: result.__setitem__("human_ui", "hidden"))
    _mutate(conn, lambda result: result.__setitem__("human_ui", "source"))
    _mutate(conn, lambda result: result.__setitem__("human_ui", "panel"))
    assert _tables(conn) == []


def test_a_false_required_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("machine_readable", False))
    _mutate(conn, lambda result: result.__setitem__("schemas_inspectable", 1))
    _mutate(conn, lambda result: result.__setitem__("permissions_explicit", _Text("1")))
    assert _tables(conn) == []


def test_a_true_closed_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("scrapes_html", True))
    _mutate(conn, lambda result: result.__setitem__("hidden_verb", True))
    _mutate(conn, lambda result: result.__setitem__("ui_first", "no"))
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_agent_first_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_manifest"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_agent_first_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_agent_first")),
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
        result["stored"] = _Text("agent-unstored")

    created = _with(conn, named)
    assert created["stored"] == "agent-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("grants", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("agent-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("joins", _Text("no")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["balance"] is False
    assert created["fee"] is False
    assert _rows(conn) == [ROW]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_planted_different_human_ui_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[8] = "none"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_agent_first ({_COLUMNS})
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
        INSERT INTO live_plugin_agent_first ({_COLUMNS})
        VALUES ({', '.join('?' for _ in ROW)})
        """,
        ROW,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[12] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_agent_first ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_human_ui_for_the_same_plugin_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def renamed(result: dict[str, object]) -> None:
        result["human_ui"] = "none"

    _mutate(conn, renamed)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_agent_first SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_agent_first")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
