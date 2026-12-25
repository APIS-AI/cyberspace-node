"""A plugin reference is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_reference as reference  # noqa: E402
import sprawl_live_plugin_reference as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "plugin-lamp",
    convenience_view: int = 0,
) -> tuple[object, ...]:
    return (
        "plugin_reference",
        plugin_id,
        "metadata",
        "inspect_execute",
        "one_rendering",
        convenience_view,
        1,
        0,
        1,
        1,
    )


ROW = _row()
DOOR = _row(plugin_id="plugin-door", convenience_view=1)
SIGN = _row(plugin_id="plugin-sign", convenience_view=1)

_COLUMNS = """
    kind, plugin_id, controls, action_path, browser_role, convenience_view,
    works_without_browser, only_place, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-reference-")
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
        "controls": "metadata",
        "action_path": "inspect_execute",
        "works_without_browser": True,
    }
    fields.update(overrides)
    return fields


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_reference(conn, **_fields(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_reference
            ORDER BY plugin_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except reference.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "plugin-lamp",
    convenience_view: bool = False,
) -> None:
    assert result["kind"] == "plugin_reference"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["controls"] == "metadata"
    assert type(result["controls"]) is str
    assert result["action_path"] == "inspect_execute"
    assert type(result["action_path"]) is str
    assert result["browser_role"] == "one_rendering"
    assert type(result["browser_role"]) is str
    assert result["convenience_view"] is convenience_view
    assert result["works_without_browser"] is True
    assert result["only_place"] is False
    assert result["renders"] is False
    assert result["joins"] is False
    assert result["installs"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "reference-secret" not in rendered
    assert "reference-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "reference-secret" not in dumped
    assert "reference-unstored" not in dumped
    assert "stored" not in dumped
    assert "renders" not in dumped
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
    original = live.check_plugin_reference

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_reference = wrapped
    try:
        return _store(conn, **overrides)
    finally:
        live.check_plugin_reference = original


def _mutate(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> None:
    original = live.check_plugin_reference

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_reference = wrapped
    try:
        try:
            _store(conn, **overrides)
        except reference.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_reference = original


def test_a_plugin_reference_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _store(conn)
    _reading(created)
    assert created["convenience_view"] is False
    assert _rows(conn) == [ROW]
    assert _tables(conn) == ["live_plugin_reference"]
    _stays_off(_dump(conn))


def test_the_same_plugin_id_does_not_write_again() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, renders=False, joins=False, holds_sol=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_plugin_id_is_another_row() -> None:
    conn = _private()
    _store(conn)
    other = _store(conn, plugin_id="plugin-door", convenience_view=True)
    _reading(other, plugin_id="plugin-door", convenience_view=True)
    quiet = _store(conn, plugin_id="plugin-sign", convenience_view=True)
    _reading(quiet, plugin_id="plugin-sign", convenience_view=True)
    assert _rows(conn) == [DOOR, ROW, SIGN]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_reference(
        conn,
        plugin_id="plugin-lamp",
        controls="metadata",
        action_path="inspect_execute",
        works_without_browser=True,
    )
    _reading(created)
    assert created["convenience_view"] is False
    assert created["only_place"] is False
    assert created["renders"] is False
    assert _rows(conn) == [ROW]


def test_an_empty_plugin_id_is_checked_before_the_controls() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", controls="browser")
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("plugin-lamp"))


def test_bad_controls_are_checked_before_the_action_path() -> None:
    conn = _private()
    _refuses(conn, "bad_controls", controls="", action_path="custom_route")
    _refuses(conn, "bad_controls", controls=_Text("metadata"))
    _refuses(conn, "bad_controls", controls="panel")
    _refuses(conn, "browser_only", controls="browser")
    _refuses(conn, "browser_only", controls="html")
    _refuses(conn, "hardcoded_client", controls="hardcoded")


def test_a_bad_action_path_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_path", action_path="")
    _refuses(conn, "bad_path", action_path=_Text("inspect_execute"))
    _refuses(conn, "bad_path", action_path="direct")
    _refuses(conn, "custom_route", action_path="custom_route")
    _refuses(conn, "browser_only", action_path="browser")


def test_a_browser_only_claim_or_a_render_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "convenience_view", convenience_view="yes")
    _refuses(conn, "works_without_browser", works_without_browser="yes")
    _refuses(conn, "browser_only", works_without_browser=False)
    _refuses(conn, "only_place", only_place="yes")
    _refuses(conn, "only_place", only_place=True)
    _refuses(conn, "renders", renders="yes")
    _refuses(conn, "does_not_render", renders=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "does_not_install", installs=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "joins", joins="no")


def test_a_missing_fixed_field_records_the_defaults() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for field in (
            "kind",
            "readable",
            "stored",
            "browser_role",
            "works_without_browser",
            "only_place",
            "accepted",
            "renders",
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


def test_a_missing_convenience_view_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("convenience_view")

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_missing_plugin_id_on_the_result_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("plugin_id")

    _mutate(conn, drop)
    assert _tables(conn) == []


def test_a_missing_controls_or_action_path_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("controls"))
    _mutate(conn, lambda result: result.pop("action_path"))
    assert _tables(conn) == []


def test_a_returned_controls_that_is_not_metadata_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("controls", ""))
    _mutate(conn, lambda result: result.__setitem__("controls", _Text("metadata")))
    _mutate(conn, lambda result: result.__setitem__("controls", "browser"))
    _mutate(conn, lambda result: result.__setitem__("controls", "hardcoded"))
    _mutate(conn, lambda result: result.__setitem__("controls", "html"))
    _mutate(conn, lambda result: result.__setitem__("controls", "panel"))
    assert _tables(conn) == []


def test_a_returned_action_path_that_is_not_inspect_execute_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("action_path", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("action_path", _Text("inspect_execute")),
    )
    _mutate(conn, lambda result: result.__setitem__("action_path", "custom_route"))
    _mutate(conn, lambda result: result.__setitem__("action_path", "browser"))
    _mutate(conn, lambda result: result.__setitem__("action_path", "direct"))
    assert _tables(conn) == []


def test_a_returned_browser_role_that_is_not_one_rendering_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("browser_role", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("browser_role", _Text("one_rendering")),
    )
    _mutate(conn, lambda result: result.__setitem__("browser_role", "source"))
    assert _tables(conn) == []


def test_a_convenience_view_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("convenience_view", 1))
    _mutate(conn, lambda result: result.__setitem__("convenience_view", _Text("no")))
    assert _tables(conn) == []


def test_a_false_works_without_browser_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("works_without_browser", False))
    _mutate(conn, lambda result: result.__setitem__("works_without_browser", 1))
    assert _tables(conn) == []


def test_a_true_only_place_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("only_place", True))
    _mutate(conn, lambda result: result.__setitem__("only_place", "no"))
    assert _tables(conn) == []


def test_a_kind_that_is_not_plugin_reference_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_agent_first"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_reference_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_reference")),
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
        result["stored"] = _Text("reference-unstored")

    created = _with(conn, named)
    assert created["stored"] == "reference-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("renders", True))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("reference-secret")))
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


def test_a_planted_different_convenience_view_leaves_the_row() -> None:
    conn = _private()
    planted = list(ROW)
    planted[5] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_reference ({_COLUMNS})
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
        INSERT INTO live_plugin_reference ({_COLUMNS})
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
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_reference ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_convenience_view_for_the_same_plugin_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)

    def viewed(result: dict[str, object]) -> None:
        result["convenience_view"] = True

    _mutate(conn, viewed)
    assert _dump(conn) == before
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_reference SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_reference")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
