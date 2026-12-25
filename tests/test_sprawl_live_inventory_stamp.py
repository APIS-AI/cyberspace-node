"""An inventory stamp is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_stamp as stamp  # noqa: E402
import sprawl_live_inventory_stamp as live  # noqa: E402


class _Text(str):
    pass


ROW = (
    "inventory_stamp",
    "plugin-document",
    "def-document",
    "notes",
    "entry-1",
    "entry-2",
    "hash-blank",
    1,
    0,
    1,
    1,
    1,
)

_COLUMNS = """
    kind, plugin_id, definition_id, folder, entry_id, second_entry_id,
    content_hash, plugin_on, caller_body, bytes_once, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "folder": "notes",
        "entry_id": "entry-1",
        "second_entry_id": "entry-2",
        "content_hash": "hash-blank",
        "second_hash": "hash-blank",
        "plugin_on": True,
    }
    fields.update(overrides)
    return live.store_inventory_stamp(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_inventory_stamp'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_inventory_stamp
            ORDER BY plugin_id, definition_id, folder, entry_id,
                second_entry_id, content_hash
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
    original = live.check_inventory_stamp

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_stamp = wrapped
    try:
        with pytest.raises(stamp.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_inventory_stamp = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_inventory_stamp

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_stamp = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_inventory_stamp = original


def test_two_entries_share_one_hash() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "inventory_stamp"
    assert created["plugin_id"] == "plugin-document"
    assert created["folder"] == "notes"
    assert created["entry_id"] == "entry-1"
    assert created["second_entry_id"] == "entry-2"
    assert created["content_hash"] == "hash-blank"
    assert created["plugin_on"] is True
    assert created["caller_body"] is False
    assert created["bytes_once"] is True
    assert created["joins"] is False
    assert created["stored"] is False
    assert "second_hash" not in created
    assert _rows(conn) == [ROW]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_stamp)")
    ]
    assert names == [
        "kind",
        "plugin_id",
        "definition_id",
        "folder",
        "entry_id",
        "second_entry_id",
        "content_hash",
        "plugin_on",
        "caller_body",
        "bytes_once",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "second_hash" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_inventory_stamp"]


def test_a_different_hash_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(
        conn,
        content_hash="hash-other",
        second_hash="hash-other",
    )
    assert other["content_hash"] == "hash-other"
    spaced = _save(conn, folder=" ")
    assert spaced["folder"] == " "
    assert spaced["stored"] is False
    assert _rows(conn) == [
        (
            "inventory_stamp",
            "plugin-document",
            "def-document",
            " ",
            "entry-1",
            "entry-2",
            "hash-blank",
            1,
            0,
            1,
            1,
            1,
        ),
        ROW,
        (
            "inventory_stamp",
            "plugin-document",
            "def-document",
            "notes",
            "entry-1",
            "entry-2",
            "hash-other",
            1,
            0,
            1,
            1,
            1,
        ),
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"plugin_on": False}, "plugin_off"),
        ({"plugin_on": "stamp-secret"}, "plugin_off"),
        ({"caller_body": True}, "not_the_template"),
        ({"second_entry_id": "entry-1"}, "own_row"),
        ({"second_hash": "hash-other"}, "same_hash"),
        ({"folder": "object"}, "skeleton_holds_no_items"),
        ({"plugin_id": ""}, "id_missing"),
        ({"entry_id": _Text("entry-1")}, "id_missing"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(stamp.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "stamp-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(stamp.ObservationError) as caught:
        live.store_inventory_stamp(
            None,
            plugin_id="plugin-document",
            definition_id="def-document",
            folder="notes",
            entry_id="entry-1",
            second_entry_id="entry-2",
            content_hash="hash-blank",
            second_hash="hash-blank",
            plugin_on=True,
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


def test_a_missing_plugin_on_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["plugin_on"]
        del result["caller_body"]
        del result["bytes_once"]

    created = _with(conn, drop)
    assert "plugin_on" not in created
    assert "bytes_once" not in created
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
    assert _tables(conn) == []


def test_an_empty_plugin_id_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_id"] = ""

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["folder"] = _Text("notes")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "inventory_type"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("inventory_stamp")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_false_plugin_on_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_on"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["bytes_once"] = 0

    _mutate(conn, counted)

    def body(result: dict[str, object]) -> None:
        result["caller_body"] = True

    _mutate(conn, body)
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


def test_a_planted_second_hash_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["second_hash"] = "stamp-secret"

    _mutate(conn, named)
    assert _tables(conn) == []
    assert "stamp-secret" not in repr(_rows(conn))


def test_a_null_second_hash_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["second_hash"] = None

    created = _with(conn, named)
    assert created["second_hash"] is None
    assert _rows(conn) == [ROW]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_stamp)")
    ]
    assert "second_hash" not in names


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
        INSERT INTO live_inventory_stamp ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_bit_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROW)
    planted[7] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_six_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["bytes_once"] is True
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ROW]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_inventory_stamp SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_stamp")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
