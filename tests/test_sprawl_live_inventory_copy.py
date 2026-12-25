"""An inventory copy is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_copy as copied  # noqa: E402
import sprawl_live_inventory_copy as live  # noqa: E402


class _Text(str):
    pass


class _List(list):
    pass


ROW = (
    "inventory_copy",
    "copy",
    "entry-1",
    "notes",
    "notes",
    "entry-2",
    "hash-blank",
    "copy",
    1,
    1,
    1,
)

DRAG = (
    "inventory_copy",
    "drag",
    "entry-1",
    "notes",
    "archive",
    "entry-1",
    "hash-blank",
    "",
    0,
    1,
    1,
)

_COLUMNS = """
    kind, action, entry_id, folder, destination_folder, result_entry_id,
    content_hash, permissions, needs_copy, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "action": "copy",
        "entry_id": "entry-1",
        "folder": "notes",
        "destination_folder": "notes",
        "result_entry_id": "entry-2",
        "content_hash": "hash-blank",
        "result_hash": "hash-blank",
        "permissions": ["copy"],
    }
    fields.update(overrides)
    return live.store_inventory_copy(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_inventory_copy'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_inventory_copy
            ORDER BY action, entry_id, folder, destination_folder,
                result_entry_id, content_hash, permissions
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
    original = live.check_inventory_copy

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_copy = wrapped
    try:
        with pytest.raises(copied.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_inventory_copy = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_inventory_copy

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_copy = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_inventory_copy = original


def test_a_copy_is_a_new_row_on_the_same_hash() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "inventory_copy"
    assert created["action"] == "copy"
    assert created["entry_id"] == "entry-1"
    assert created["folder"] == "notes"
    assert created["destination_folder"] == "notes"
    assert created["result_entry_id"] == "entry-2"
    assert created["content_hash"] == "hash-blank"
    assert created["permissions"] == ["copy"]
    assert created["needs_copy"] is True
    assert created["joins"] is False
    assert created["stored"] is False
    assert "result_hash" not in created
    assert _rows(conn) == [ROW]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_copy)")
    ]
    assert names == [
        "kind",
        "action",
        "entry_id",
        "folder",
        "destination_folder",
        "result_entry_id",
        "content_hash",
        "permissions",
        "needs_copy",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "result_hash" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_inventory_copy"]


def test_a_different_claim_is_another_row() -> None:
    conn = _private()
    _save(conn)
    dragged = _save(
        conn,
        action="drag",
        destination_folder="archive",
        result_entry_id="entry-1",
        permissions=[],
    )
    assert dragged["action"] == "drag"
    assert dragged["needs_copy"] is False
    assert dragged["permissions"] == []
    assert dragged["stored"] is False
    spaced = _save(conn, folder=" ", destination_folder=" ")
    assert spaced["folder"] == " "
    other = _save(
        conn,
        content_hash="hash-other",
        result_hash="hash-other",
    )
    assert other["content_hash"] == "hash-other"
    moved = _save(conn, destination_folder="archive")
    assert moved["destination_folder"] == "archive"
    assert moved["needs_copy"] is True
    later = _save(conn, result_entry_id="entry-3")
    assert later["result_entry_id"] == "entry-3"
    source = _save(conn, entry_id="entry-9", result_entry_id="entry-8")
    assert source["entry_id"] == "entry-9"
    forward = _save(conn, permissions=["copy", "read"])
    backward = _save(conn, permissions=["read", "copy"])
    assert forward["permissions"] == ["copy", "read"]
    assert backward["permissions"] == ["read", "copy"]
    assert _rows(conn) == [
        (
            "inventory_copy",
            "copy",
            "entry-1",
            " ",
            " ",
            "entry-2",
            "hash-blank",
            "copy",
            1,
            1,
            1,
        ),
        (
            "inventory_copy",
            "copy",
            "entry-1",
            "notes",
            "archive",
            "entry-2",
            "hash-blank",
            "copy",
            1,
            1,
            1,
        ),
        ROW,
        (
            "inventory_copy",
            "copy",
            "entry-1",
            "notes",
            "notes",
            "entry-2",
            "hash-blank",
            "copy\nread",
            1,
            1,
            1,
        ),
        (
            "inventory_copy",
            "copy",
            "entry-1",
            "notes",
            "notes",
            "entry-2",
            "hash-blank",
            "read\ncopy",
            1,
            1,
            1,
        ),
        (
            "inventory_copy",
            "copy",
            "entry-1",
            "notes",
            "notes",
            "entry-2",
            "hash-other",
            "copy",
            1,
            1,
            1,
        ),
        (
            "inventory_copy",
            "copy",
            "entry-1",
            "notes",
            "notes",
            "entry-3",
            "hash-blank",
            "copy",
            1,
            1,
            1,
        ),
        (
            "inventory_copy",
            "copy",
            "entry-9",
            "notes",
            "notes",
            "entry-8",
            "hash-blank",
            "copy",
            1,
            1,
            1,
        ),
        DRAG,
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"action": "clone"}, "bad_action"),
        ({"action": "copy-secret"}, "bad_action"),
        ({"action": _Text("copy")}, "bad_action"),
        ({"entry_id": ""}, "id_missing"),
        ({"folder": ""}, "id_missing"),
        ({"content_hash": None}, "id_missing"),
        ({"folder": "object"}, "skeleton_holds_no_items"),
        ({"destination_folder": "object"}, "skeleton_holds_no_items"),
        ({"permissions": None}, "bad_permissions"),
        ({"permissions": "copy"}, "bad_permissions"),
        ({"permissions": [""]}, "bad_permissions"),
        ({"permissions": ["copy", "copy"]}, "bad_permissions"),
        ({"permissions": [_Text("copy")]}, "bad_permissions"),
        ({"result_hash": "hash-other"}, "same_hash"),
        ({"permissions": []}, "copy_permission"),
        ({"result_entry_id": "entry-1"}, "own_row"),
        (
            {
                "action": "drag",
                "destination_folder": "archive",
                "result_entry_id": "entry-2",
            },
            "same_entry",
        ),
        (
            {"action": "drag", "result_entry_id": "entry-1"},
            "folder_changes",
        ),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(copied.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "copy-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(copied.ObservationError) as caught:
        live.store_inventory_copy(
            None,
            action="copy",
            entry_id="entry-1",
            folder="notes",
            destination_folder="notes",
            result_entry_id="entry-2",
            content_hash="hash-blank",
            result_hash="hash-blank",
            permissions=["copy"],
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


def test_a_missing_needs_copy_still_records_as_that_bit() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["needs_copy"]

    created = _with(conn, drop)
    assert "needs_copy" not in created
    dragged = _with(
        conn,
        drop,
        action="drag",
        destination_folder="archive",
        result_entry_id="entry-1",
        permissions=[],
    )
    assert "needs_copy" not in dragged
    assert _rows(conn) == [ROW, DRAG]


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

    def action(result: dict[str, object]) -> None:
        del result["action"]

    _mutate(conn, action)

    def granted(result: dict[str, object]) -> None:
        del result["permissions"]

    _mutate(conn, granted)
    assert _tables(conn) == []


def test_a_bad_key_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["folder"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["folder"] = _Text("notes")

    _mutate(conn, subclass)

    def named(result: dict[str, object]) -> None:
        result["action"] = "clone"

    _mutate(conn, named)

    def acted(result: dict[str, object]) -> None:
        result["action"] = _Text("copy")

    _mutate(conn, acted)
    assert _tables(conn) == []


def test_a_bad_permission_list_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def text(result: dict[str, object]) -> None:
        result["permissions"] = "copy-secret"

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
    assert "copy-secret" not in repr(_rows(conn))


def test_a_needs_copy_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["needs_copy"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["needs_copy"] = 1

    _mutate(conn, counted)

    def dragged(result: dict[str, object]) -> None:
        result["needs_copy"] = True

    _mutate(
        conn,
        dragged,
        action="drag",
        destination_folder="archive",
        result_entry_id="entry-1",
        permissions=[],
    )
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "inventory_stamp"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("inventory_copy")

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


def test_a_planted_result_hash_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["result_hash"] = "copy-secret"

    _mutate(conn, named)
    assert _tables(conn) == []
    assert "copy-secret" not in repr(_rows(conn))


def test_a_null_result_hash_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["result_hash"] = None

    created = _with(conn, named)
    assert created["result_hash"] is None
    assert _rows(conn) == [ROW]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_copy)")
    ]
    assert "result_hash" not in names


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
        INSERT INTO live_inventory_copy ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_bit_for_the_same_seven_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[8] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_seven_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["needs_copy"] is True
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_inventory_copy SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_copy")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
