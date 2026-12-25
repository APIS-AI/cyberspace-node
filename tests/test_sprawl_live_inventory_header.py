"""An inventory header is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_header as header  # noqa: E402
import sprawl_live_inventory_header as live  # noqa: E402


class _Text(str):
    pass


class _List(list):
    pass


ROW = (
    "inventory_header",
    "entry-1",
    "notes",
    "blank",
    "copy",
    "def-document",
    "plugin-document",
    "hash-blank",
    "notes",
    "object",
    0,
    0,
    0,
    1,
    1,
)

_COLUMNS = """
    kind, entry_id, folder, name, permissions, definition_id, plugin_id,
    content_hash, personal_folder, skeleton_folder, skeleton_count,
    includes_body, personal_in_skeleton, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "entry_id": "entry-1",
        "folder": "notes",
        "name": "blank",
        "permissions": ["copy"],
        "definition_id": "def-document",
        "plugin_id": "plugin-document",
        "content_hash": "hash-blank",
        "skeleton_folder": "object",
        "skeleton_count": 0,
        "personal_folder": "notes",
    }
    fields.update(overrides)
    return live.store_inventory_header(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_inventory_header'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_inventory_header
            ORDER BY entry_id, folder, name, permissions, definition_id,
                plugin_id, content_hash, personal_folder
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
    original = live.check_inventory_header

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_header = wrapped
    try:
        with pytest.raises(header.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_inventory_header = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_inventory_header

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_header = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_inventory_header = original


def _row(
    *,
    entry_id: str = "entry-1",
    folder: str = "notes",
    name: str = "blank",
    permissions: str = "copy",
    definition_id: str = "def-document",
    plugin_id: str = "plugin-document",
    content_hash: str = "hash-blank",
    personal_folder: str = "notes",
) -> tuple[object, ...]:
    return (
        "inventory_header",
        entry_id,
        folder,
        name,
        permissions,
        definition_id,
        plugin_id,
        content_hash,
        personal_folder,
        "object",
        0,
        0,
        0,
        1,
        1,
    )


def test_the_reply_is_the_header() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "inventory_header"
    assert created["entry_id"] == "entry-1"
    assert created["folder"] == "notes"
    assert created["name"] == "blank"
    assert created["permissions"] == ["copy"]
    assert created["definition_id"] == "def-document"
    assert created["plugin_id"] == "plugin-document"
    assert created["content_hash"] == "hash-blank"
    assert created["personal_folder"] == "notes"
    assert created["skeleton_folder"] == "object"
    assert created["skeleton_count"] == 0
    assert created["includes_body"] is False
    assert created["personal_in_skeleton"] is False
    assert created["joins"] is False
    assert created["stored"] is False
    assert _rows(conn) == [ROW]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_header)")
    ]
    assert names == [
        "kind",
        "entry_id",
        "folder",
        "name",
        "permissions",
        "definition_id",
        "plugin_id",
        "content_hash",
        "personal_folder",
        "skeleton_folder",
        "skeleton_count",
        "includes_body",
        "personal_in_skeleton",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_inventory_header"]


def test_a_different_header_is_another_row() -> None:
    conn = _private()
    _save(conn)
    spaced = _save(conn, folder=" ")
    assert spaced["folder"] == " "
    named = _save(conn, name=" ")
    assert named["name"] == " "
    empty = _save(conn, permissions=[])
    assert empty["permissions"] == []
    personal = _save(conn, personal_folder="archive")
    assert personal["personal_folder"] == "archive"
    other = _save(conn, content_hash="hash-other")
    assert other["content_hash"] == "hash-other"
    forward = _save(conn, permissions=["copy", "read"])
    backward = _save(conn, permissions=["read", "copy"])
    assert forward["permissions"] == ["copy", "read"]
    assert backward["permissions"] == ["read", "copy"]
    plugin = _save(conn, plugin_id="plugin-other")
    assert plugin["plugin_id"] == "plugin-other"
    defined = _save(conn, definition_id="def-other")
    assert defined["definition_id"] == "def-other"
    entry = _save(conn, entry_id="entry-9")
    assert entry["entry_id"] == "entry-9"
    assert entry["stored"] is False
    assert _rows(conn) == [
        _row(folder=" "),
        _row(name=" "),
        _row(permissions=""),
        _row(personal_folder="archive"),
        ROW,
        _row(content_hash="hash-other"),
        _row(plugin_id="plugin-other"),
        _row(definition_id="def-other"),
        _row(permissions="copy\nread"),
        _row(permissions="read\ncopy"),
        _row(entry_id="entry-9"),
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"includes_body": True}, "body_stays_out"),
        ({"includes_body": "header-secret"}, "body_stays_out"),
        ({"skeleton_folder": "items"}, "skeleton_folder"),
        ({"skeleton_count": 1}, "empty_skeleton"),
        ({"skeleton_count": True}, "empty_skeleton"),
        ({"skeleton_count": None}, "empty_skeleton"),
        ({"folder": "object"}, "skeleton_holds_no_items"),
        ({"personal_folder": "object"}, "not_in_the_skeleton"),
        ({"personal_in_skeleton": True}, "not_in_the_skeleton"),
        ({"personal_in_skeleton": 1}, "not_in_the_skeleton"),
        ({"permissions": None}, "bad_permissions"),
        ({"permissions": "copy"}, "bad_permissions"),
        ({"permissions": ["copy", "copy"]}, "bad_permissions"),
        ({"permissions": [_Text("copy")]}, "bad_permissions"),
        ({"entry_id": ""}, "id_missing"),
        ({"name": None}, "id_missing"),
        ({"plugin_id": ""}, "id_missing"),
        ({"content_hash": ""}, "id_missing"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(header.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "header-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(header.ObservationError) as caught:
        live.store_inventory_header(
            None,
            entry_id="entry-1",
            folder="notes",
            name="blank",
            permissions=["copy"],
            definition_id="def-document",
            plugin_id="plugin-document",
            content_hash="hash-blank",
            skeleton_folder="object",
            skeleton_count=0,
            personal_folder="notes",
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


def test_a_missing_constant_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["skeleton_folder"]
        del result["skeleton_count"]
        del result["includes_body"]
        del result["personal_in_skeleton"]

    created = _with(conn, drop)
    assert "skeleton_folder" not in created
    assert "skeleton_count" not in created
    assert "includes_body" not in created
    assert _rows(conn) == [ROW]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [ROW]
    assert "joins" not in repr(_rows(conn))


def test_a_missing_entry_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["entry_id"]

    _mutate(conn, drop)

    def granted(result: dict[str, object]) -> None:
        del result["permissions"]

    _mutate(conn, granted)

    def personal(result: dict[str, object]) -> None:
        del result["personal_folder"]

    _mutate(conn, personal)
    assert _tables(conn) == []


def test_a_bad_key_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["name"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["folder"] = _Text("notes")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_permission_list_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def text(result: dict[str, object]) -> None:
        result["permissions"] = "header-secret"

    _mutate(conn, text)

    def grouped(result: dict[str, object]) -> None:
        result["permissions"] = _List(["copy"])

    _mutate(conn, grouped)

    def blank(result: dict[str, object]) -> None:
        result["permissions"] = [""]

    _mutate(conn, blank)

    def word(result: dict[str, object]) -> None:
        result["permissions"] = [_Text("copy")]

    _mutate(conn, word)

    def repeated(result: dict[str, object]) -> None:
        result["permissions"] = ["copy", "copy"]

    _mutate(conn, repeated)
    assert _tables(conn) == []
    assert "header-secret" not in repr(_rows(conn))


def test_a_bad_skeleton_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["skeleton_folder"] = "items"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["skeleton_folder"] = _Text("object")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["skeleton_count"] = 1

    _mutate(conn, counted)

    def flagged(result: dict[str, object]) -> None:
        result["skeleton_count"] = False

    _mutate(conn, flagged)

    def body(result: dict[str, object]) -> None:
        result["includes_body"] = True

    _mutate(conn, body)

    def personal(result: dict[str, object]) -> None:
        result["personal_in_skeleton"] = 0

    _mutate(conn, personal)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "inventory_copy"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("inventory_header")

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
        INSERT INTO live_inventory_header ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_bit_for_the_same_eight_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[11] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_eight_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["includes_body"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_inventory_header SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_header")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
