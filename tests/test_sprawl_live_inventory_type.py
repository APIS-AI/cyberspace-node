"""An inventory type is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_type as kind  # noqa: E402
import sprawl_live_inventory_type as live  # noqa: E402


class _Text(str):
    pass


ROW = (
    "inventory_type",
    "plugin-document",
    "def-document",
    "document",
    0,
    0,
    0,
    0,
    0,
    0,
    1,
    1,
)

_COLUMNS = """
    kind, plugin_id, definition_id, label, built, handles, core_template,
    core_handler, template_in_list, reject_unknown, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "label": "document",
    }
    fields.update(overrides)
    return live.store_inventory_type(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_inventory_type'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_inventory_type
            ORDER BY plugin_id, definition_id, label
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
    original = live.check_inventory_type

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_type = wrapped
    try:
        with pytest.raises(kind.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_inventory_type = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_inventory_type

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_type = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_inventory_type = original


def test_a_type_is_one_unbuilt_plugin() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "inventory_type"
    assert created["plugin_id"] == "plugin-document"
    assert created["definition_id"] == "def-document"
    assert created["label"] == "document"
    assert created["built"] is False
    assert created["handles"] is False
    assert created["core_template"] is False
    assert created["joins"] is False
    assert created["stored"] is False
    assert _rows(conn) == [ROW]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_type)")
    ]
    assert names == [
        "kind",
        "plugin_id",
        "definition_id",
        "label",
        "built",
        "handles",
        "core_template",
        "core_handler",
        "template_in_list",
        "reject_unknown",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_inventory_type"]


def test_a_different_label_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(conn, label="material", plugin_id="plugin-material")
    assert other["label"] == "material"
    assert other["stored"] is False
    blank = _save(conn, label=" ")
    assert blank["label"] == " "
    defined = _save(conn, definition_id="def-other")
    assert defined["definition_id"] == "def-other"
    assert _rows(conn) == [
        (
            "inventory_type",
            "plugin-document",
            "def-document",
            " ",
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
        ),
        ROW,
        (
            "inventory_type",
            "plugin-document",
            "def-other",
            "document",
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
        ),
        (
            "inventory_type",
            "plugin-material",
            "def-document",
            "material",
            0,
            0,
            0,
            0,
            0,
            0,
            1,
            1,
        ),
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"plugin_id": ""}, "id_missing"),
        ({"definition_id": ""}, "id_missing"),
        ({"label": ""}, "id_missing"),
        ({"label": _Text("document")}, "id_missing"),
        ({"built": True}, "unbuilt"),
        ({"built": "type-secret"}, "unbuilt"),
        ({"handles": True}, "does_not_handle"),
        ({"core_template": True}, "core_ships_no_template"),
        ({"core_handler": True}, "not_in_core"),
        ({"template_in_list": True}, "template_stays_out"),
        ({"reject_unknown": True}, "unknown_stays"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(kind.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "type-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(kind.ObservationError) as caught:
        live.store_inventory_type(
            None,
            plugin_id="plugin-document",
            definition_id="def-document",
            label="document",
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    _with(conn, drop)
    assert _rows(conn) == [ROW]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _with(conn, drop)
    assert _rows(conn) == [ROW]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    _with(conn, drop)
    assert _rows(conn) == [ROW]


def test_a_missing_built_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["built"]
        del result["handles"]
        del result["core_template"]

    created = _with(conn, drop)
    assert "built" not in created
    assert _rows(conn) == [ROW]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [ROW]
    assert "joins" not in repr(_rows(conn))


def test_a_missing_label_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["label"]

    _mutate(conn, drop)

    def empty(result: dict[str, object]) -> None:
        result["plugin_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["definition_id"] = _Text("def-document")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "inventory_stamp"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("inventory_type")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_true_built_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["built"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["reject_unknown"] = 0

    _mutate(conn, counted)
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
    assert _rows(conn) == [ROW]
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
    assert _rows(conn) == [ROW]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_inventory_type ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_bit_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[4] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_three_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["built"] is False
    assert again["label"] == "document"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_inventory_type SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_type")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
