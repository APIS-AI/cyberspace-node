"""An inventory read is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_read as reading  # noqa: E402
import sprawl_live_inventory_read as live  # noqa: E402


class _Text(str):
    pass


FOLDERS = (
    "inventory_read",
    "plugin-document",
    "document",
    "notes",
    "folders",
    0,
    0,
    0,
    0,
    1,
    1,
)

HEADERS = (
    "inventory_read",
    "plugin-document",
    "document",
    "notes",
    "headers",
    1,
    0,
    0,
    0,
    1,
    1,
)

BODY = (
    "inventory_read",
    "plugin-document",
    "document",
    "notes",
    "body",
    1,
    1,
    0,
    0,
    1,
    1,
)

_COLUMNS = """
    kind, plugin_id, label, folder, step, opened, includes_body,
    includes_template, carries_bytes, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-document",
        "label": "document",
        "folder": "notes",
        "step": "folders",
        "opened": False,
    }
    fields.update(overrides)
    return live.store_inventory_read(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_inventory_read'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_inventory_read
            ORDER BY plugin_id, label, folder, step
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
    original = live.check_inventory_read

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_read = wrapped
    try:
        with pytest.raises(reading.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_inventory_read = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_inventory_read

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_read = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_inventory_read = original


def test_a_closed_folder_is_a_name() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "inventory_read"
    assert created["plugin_id"] == "plugin-document"
    assert created["label"] == "document"
    assert created["folder"] == "notes"
    assert created["step"] == "folders"
    assert created["opened"] is False
    assert created["includes_body"] is False
    assert created["includes_template"] is False
    assert created["carries_bytes"] is False
    assert created["joins"] is False
    assert created["stored"] is False
    assert _rows(conn) == [FOLDERS]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_read)")
    ]
    assert names == [
        "kind",
        "plugin_id",
        "label",
        "folder",
        "step",
        "opened",
        "includes_body",
        "includes_template",
        "carries_bytes",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_inventory_read"]


def test_a_different_claim_is_another_row() -> None:
    conn = _private()
    _save(conn)
    opened = _save(conn, step="headers", opened=True)
    assert opened["step"] == "headers"
    assert opened["opened"] is True
    assert opened["includes_body"] is False
    assert opened["stored"] is False
    further = _save(conn, step="body", opened=True, includes_body=True)
    assert further["step"] == "body"
    assert further["opened"] is True
    assert further["includes_body"] is True
    assert further["carries_bytes"] is False
    spaced = _save(conn, folder=" ")
    assert spaced["folder"] == " "
    labeled = _save(conn, label=" ")
    assert labeled["label"] == " "
    other = _save(conn, plugin_id="plugin-other")
    assert other["plugin_id"] == "plugin-other"
    material = _save(conn, label="material")
    assert material["label"] == "material"
    assert _rows(conn) == [
        (
            "inventory_read",
            "plugin-document",
            " ",
            "notes",
            "folders",
            0,
            0,
            0,
            0,
            1,
            1,
        ),
        (
            "inventory_read",
            "plugin-document",
            "document",
            " ",
            "folders",
            0,
            0,
            0,
            0,
            1,
            1,
        ),
        BODY,
        FOLDERS,
        HEADERS,
        (
            "inventory_read",
            "plugin-document",
            "material",
            "notes",
            "folders",
            0,
            0,
            0,
            0,
            1,
            1,
        ),
        (
            "inventory_read",
            "plugin-other",
            "document",
            "notes",
            "folders",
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
        ({"step": "file"}, "bad_step"),
        ({"step": "read-secret"}, "bad_step"),
        ({"step": _Text("folders")}, "bad_step"),
        ({"plugin_id": ""}, "id_missing"),
        ({"label": ""}, "id_missing"),
        ({"folder": None}, "id_missing"),
        ({"opened": True}, "still_closed"),
        ({"includes_body": True}, "body_is_a_further_read"),
        ({"step": "headers", "opened": False}, "not_open"),
        (
            {"step": "headers", "opened": True, "includes_body": True},
            "body_is_a_further_read",
        ),
        (
            {"step": "body", "opened": False, "includes_body": True},
            "not_open",
        ),
        (
            {"step": "body", "opened": True, "includes_body": False},
            "further_read",
        ),
        ({"includes_template": True}, "template_stays_out"),
        ({"includes_template": "template"}, "template_stays_out"),
        ({"carries_bytes": True}, "does_not_carry"),
        ({"carries_bytes": 1}, "does_not_carry"),
        ({"folder": "object"}, "skeleton_holds_no_items"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"opened": 1}, "not_open"),
    )
    for overrides, code in refusals:
        with pytest.raises(reading.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "read-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(reading.ObservationError) as caught:
        live.store_inventory_read(
            None,
            plugin_id="plugin-document",
            label="document",
            folder="notes",
            step="folders",
            opened=False,
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    _with(conn, drop)
    assert _rows(conn) == [FOLDERS]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _with(conn, drop)
    assert _rows(conn) == [FOLDERS]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    _with(conn, drop)
    assert _rows(conn) == [FOLDERS]


def test_a_missing_opened_still_records_as_that_bit() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["opened"]

    created = _with(conn, drop)
    assert "opened" not in created
    further = _with(conn, drop, step="body", opened=True, includes_body=True)
    assert "opened" not in further
    assert _rows(conn) == [BODY, FOLDERS]


def test_a_missing_includes_body_still_records_as_that_bit() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["includes_body"]

    created = _with(conn, drop)
    assert "includes_body" not in created
    further = _with(conn, drop, step="body", opened=True, includes_body=True)
    assert "includes_body" not in further
    assert _rows(conn) == [BODY, FOLDERS]


def test_a_missing_includes_template_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["includes_template"]

    created = _with(conn, drop)
    assert "includes_template" not in created
    assert _rows(conn) == [FOLDERS]


def test_a_missing_carries_bytes_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["carries_bytes"]

    created = _with(conn, drop)
    assert "carries_bytes" not in created
    assert _rows(conn) == [FOLDERS]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [FOLDERS]
    assert "joins" not in repr(_rows(conn))


def test_a_missing_plugin_is_history_rewrite() -> None:
    conn = _private()

    def plugin(result: dict[str, object]) -> None:
        del result["plugin_id"]

    _mutate(conn, plugin)

    def label(result: dict[str, object]) -> None:
        del result["label"]

    _mutate(conn, label)

    def folder(result: dict[str, object]) -> None:
        del result["folder"]

    _mutate(conn, folder)

    def step(result: dict[str, object]) -> None:
        del result["step"]

    _mutate(conn, step)
    assert _tables(conn) == []


def test_a_bad_key_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["folder"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["label"] = _Text("document")

    _mutate(conn, subclass)

    def named(result: dict[str, object]) -> None:
        result["step"] = "file"

    _mutate(conn, named)

    def acted(result: dict[str, object]) -> None:
        result["step"] = _Text("folders")

    _mutate(conn, acted)
    assert _tables(conn) == []


def test_an_opened_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def opened(result: dict[str, object]) -> None:
        result["opened"] = True

    _mutate(conn, opened)

    def counted(result: dict[str, object]) -> None:
        result["opened"] = 0

    _mutate(conn, counted)

    def closed(result: dict[str, object]) -> None:
        result["opened"] = False

    _mutate(conn, closed, step="headers", opened=True)
    assert _tables(conn) == []


def test_an_includes_body_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["includes_body"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["includes_body"] = 0

    _mutate(conn, counted)

    def missing(result: dict[str, object]) -> None:
        result["includes_body"] = False

    _mutate(conn, missing, step="body", opened=True, includes_body=True)
    assert _tables(conn) == []


def test_a_true_includes_template_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["includes_template"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["includes_template"] = "read-secret"

    _mutate(conn, counted)
    assert _tables(conn) == []
    assert "read-secret" not in repr(_rows(conn))


def test_a_true_carries_bytes_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["carries_bytes"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["carries_bytes"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "inventory_header"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("inventory_read")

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
    assert _rows(conn) == [FOLDERS]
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
    assert _rows(conn) == [FOLDERS]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_inventory_read ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_bit_for_the_same_four_is_history_rewrite() -> None:
    for index in (5, 6, 7, 8):
        conn = _private()
        planted = list(FOLDERS)
        planted[index] = 1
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
    assert again["opened"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [FOLDERS]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_inventory_read SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_read")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
