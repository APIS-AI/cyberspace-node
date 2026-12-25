"""An inventory document is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_document as documented  # noqa: E402
import sprawl_live_inventory_document as live  # noqa: E402


class _Text(str):
    pass


_PACKAGE = "client/plugins/packages/document"

ON = (
    "inventory_document",
    "plugin-document",
    "def-document",
    1,
    1,
    _PACKAGE,
    "",
    "text",
    0,
    1,
    1,
)

PRESENT = (
    "inventory_document",
    "plugin-document",
    "def-document",
    1,
    0,
    _PACKAGE,
    "",
    "text",
    0,
    1,
    1,
)

ABSENT = (
    "inventory_document",
    "plugin-document",
    "def-document",
    0,
    0,
    _PACKAGE,
    "",
    "text",
    0,
    1,
    1,
)

_COLUMNS = """
    kind, plugin_id, definition_id, installed, enabled, package_path,
    template_text, editor, built, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "package_path": _PACKAGE,
        "template_text": "",
        "editor": "text",
        "installed": True,
        "enabled": True,
    }
    fields.update(overrides)
    return live.store_inventory_document(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_inventory_document'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_inventory_document
            ORDER BY plugin_id, definition_id, installed, enabled
            """
        )
    ]


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_inventory_document

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_document = wrapped
    try:
        with pytest.raises(documented.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_inventory_document = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_inventory_document

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_document = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_inventory_document = original


def test_an_installed_document_that_is_on_is_that_row() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "inventory_document"
    assert created["plugin_id"] == "plugin-document"
    assert created["definition_id"] == "def-document"
    assert created["package_path"] == _PACKAGE
    assert created["template_text"] == ""
    assert created["editor"] == "text"
    assert created["installed"] is True
    assert created["enabled"] is True
    assert created["built"] is False
    assert created["joins"] is False
    assert created["stored"] is False
    assert "creates_package" not in created
    assert _rows(conn) == [ON]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_document)")
    ]
    assert names == [
        "kind",
        "plugin_id",
        "definition_id",
        "installed",
        "enabled",
        "package_path",
        "template_text",
        "editor",
        "built",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "holds_sol" not in names
    assert "creates_package" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_inventory_document"]


def test_the_three_install_states_are_rows() -> None:
    conn = _private()
    _save(conn)
    present = _save(conn, enabled=False)
    assert present["installed"] is True
    assert present["enabled"] is False
    assert present["built"] is False
    absent = _save(conn, installed=False, enabled=False)
    assert absent["installed"] is False
    assert absent["enabled"] is False
    spaced = _save(conn, plugin_id=" ")
    assert spaced["plugin_id"] == " "
    named = _save(conn, definition_id=" ")
    assert named["definition_id"] == " "
    other = _save(conn, plugin_id="plugin-other")
    assert other["plugin_id"] == "plugin-other"
    defined = _save(conn, definition_id="def-other")
    assert defined["definition_id"] == "def-other"
    assert _rows(conn) == [
        (
            "inventory_document",
            " ",
            "def-document",
            1,
            1,
            _PACKAGE,
            "",
            "text",
            0,
            1,
            1,
        ),
        (
            "inventory_document",
            "plugin-document",
            " ",
            1,
            1,
            _PACKAGE,
            "",
            "text",
            0,
            1,
            1,
        ),
        ABSENT,
        PRESENT,
        ON,
        (
            "inventory_document",
            "plugin-document",
            "def-other",
            1,
            1,
            _PACKAGE,
            "",
            "text",
            0,
            1,
            1,
        ),
        (
            "inventory_document",
            "plugin-other",
            "def-document",
            1,
            1,
            _PACKAGE,
            "",
            "text",
            0,
            1,
            1,
        ),
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"package_path": "document-secret"}, "package_path"),
        ({"package_path": "client/plugins/packages/other"}, "package_path"),
        ({"template_text": "document-secret"}, "blank_template"),
        ({"template_text": " "}, "blank_template"),
        ({"editor": "rich"}, "one_field"),
        ({"editor": ""}, "one_field"),
        ({"installed": "yes"}, "not_installed"),
        ({"installed": 1}, "not_installed"),
        ({"enabled": "on"}, "plugin_off"),
        ({"enabled": 1}, "plugin_off"),
        ({"installed": False, "enabled": True}, "not_installed"),
        ({"creates_package": True}, "unbuilt"),
        ({"creates_package": "document-secret"}, "unbuilt"),
        ({"plugin_id": ""}, "id_missing"),
        ({"definition_id": None}, "id_missing"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(documented.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "document-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(documented.ObservationError) as caught:
        live.store_inventory_document(
            None,
            plugin_id="plugin-document",
            definition_id="def-document",
            package_path=_PACKAGE,
            template_text="",
            editor="text",
            installed=True,
            enabled=True,
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    _with(conn, drop)
    assert _rows(conn) == [ON]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _with(conn, drop)
    assert _rows(conn) == [ON]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    _with(conn, drop)
    assert _rows(conn) == [ON]


def test_a_missing_package_path_still_records_as_that_path() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["package_path"]

    created = _with(conn, drop)
    assert "package_path" not in created
    assert _rows(conn) == [ON]


def test_a_missing_template_still_records_as_empty_text() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["template_text"]

    created = _with(conn, drop)
    assert "template_text" not in created
    assert _rows(conn) == [ON]


def test_a_missing_editor_still_records_as_text() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["editor"]

    created = _with(conn, drop)
    assert "editor" not in created
    assert _rows(conn) == [ON]


def test_a_missing_built_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["built"]

    created = _with(conn, drop)
    assert "built" not in created
    assert _rows(conn) == [ON]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [ON]
    assert "joins" not in repr(_rows(conn))


def test_a_missing_id_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def plugin(result: dict[str, object]) -> None:
        del result["plugin_id"]

    _mutate(conn, plugin)

    def definition(result: dict[str, object]) -> None:
        del result["definition_id"]

    _mutate(conn, definition)

    def installed(result: dict[str, object]) -> None:
        del result["installed"]

    _mutate(conn, installed)

    def enabled(result: dict[str, object]) -> None:
        del result["enabled"]

    _mutate(conn, enabled)
    assert _tables(conn) == []


def test_a_bad_key_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["plugin_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["definition_id"] = _Text("def-document")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["installed"] = 1

    _mutate(conn, counted)

    def word(result: dict[str, object]) -> None:
        result["enabled"] = "on"

    _mutate(conn, word)
    assert _tables(conn) == []
    assert "on" not in repr(_rows(conn))


def test_enabled_without_install_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def flipped(result: dict[str, object]) -> None:
        result["installed"] = False
        result["enabled"] = True

    _mutate(conn, flipped)
    assert _tables(conn) == []


def test_a_bad_package_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["package_path"] = "document-secret"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["package_path"] = _Text(_PACKAGE)

    _mutate(conn, subclass)
    assert _tables(conn) == []
    assert "document-secret" not in repr(_rows(conn))


def test_a_bad_template_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["template_text"] = "document-secret"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["template_text"] = _Text("")

    _mutate(conn, subclass)
    assert _tables(conn) == []
    assert "document-secret" not in repr(_rows(conn))


def test_a_bad_editor_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["editor"] = "rich"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["editor"] = _Text("text")

    _mutate(conn, subclass)
    assert _tables(conn) == []
    assert "rich" not in repr(_rows(conn))


def test_a_true_built_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["built"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["built"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "inventory_edit"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("inventory_document")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_creates_package_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["creates_package"] = "document-secret"

    _mutate(conn, named)
    assert _tables(conn) == []
    assert "document-secret" not in repr(_rows(conn))


def test_a_null_creates_package_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["creates_package"] = None

    created = _with(conn, named)
    assert created["creates_package"] is None
    assert _rows(conn) == [ON]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_document)")
    ]
    assert "creates_package" not in names


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = 0

    created = _with(conn, named)
    assert created["stored"] == 0
    assert _tables(conn) == []


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = False

    created = _with(conn, named)
    assert created["closed"] is False
    assert _rows(conn) == [ON]
    assert "closed" not in repr(_rows(conn))


def test_a_true_stores_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_stores_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stores"] = False

    created = _with(conn, named)
    assert created["stores"] is False
    assert _rows(conn) == [ON]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_inventory_document ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_field_for_the_same_four_is_history_rewrite() -> None:
    planted_fields = (
        (5, "client/plugins/packages/other"),
        (6, "filled"),
        (7, "rich"),
        (8, 1),
    )
    for index, planted_value in planted_fields:
        conn = _private()
        planted = list(ON)
        planted[index] = planted_value
        before = _plant(conn, planted)
        _mutate(conn, lambda result: None)
        assert "\n".join(conn.iterdump()) == before
        assert _rows(conn) == [tuple(planted)]


def test_the_same_four_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["installed"] is True
    assert again["enabled"] is True
    assert again["built"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_inventory_document SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_document")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
