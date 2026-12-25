"""An inventory type gate is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_type_gate as gated  # noqa: E402
import sprawl_live_inventory_type_gate as live  # noqa: E402


class _Text(str):
    pass


ON = (
    "inventory_type_gate",
    "plugin-document",
    "def-document",
    1,
    1,
    "plugin-document",
    1,
    1,
    1,
    1,
    1,
    1,
    1,
    1,
)

PRESENT = (
    "inventory_type_gate",
    "plugin-document",
    "def-document",
    1,
    0,
    "plugin-document",
    0,
    0,
    1,
    1,
    1,
    1,
    1,
    1,
)

ABSENT = (
    "inventory_type_gate",
    "plugin-document",
    "def-document",
    0,
    0,
    "plugin-document",
    0,
    0,
    1,
    1,
    1,
    1,
    1,
    1,
)

_COLUMNS = """
    kind, plugin_id, definition_id, installed, enabled, owner_plugin_id,
    "create", "edit", entries_stay, bytes_readable, copy_stays, move_stays,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-document",
        "definition_id": "def-document",
        "owner_plugin_id": "plugin-document",
        "installed": True,
        "enabled": True,
        "entries_stay": True,
        "bytes_readable": True,
        "copy_stays": True,
        "move_stays": True,
        "create": True,
        "edit": True,
    }
    fields.update(overrides)
    return live.store_inventory_type_gate(conn, **fields)


def _off(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "enabled": False,
        "create": False,
        "edit": False,
    }
    fields.update(overrides)
    return fields


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_inventory_type_gate'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_inventory_type_gate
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


def _mutate(conn: sqlite3.Connection, change, **overrides: object) -> None:
    original = live.check_inventory_type_gate

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_inventory_type_gate = wrapped
    try:
        with pytest.raises(gated.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_inventory_type_gate = original


def _with(
    conn: sqlite3.Connection,
    change,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_inventory_type_gate

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_inventory_type_gate = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_inventory_type_gate = original


def test_on_restores_create_and_edit() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "inventory_type_gate"
    assert created["plugin_id"] == "plugin-document"
    assert created["definition_id"] == "def-document"
    assert created["owner_plugin_id"] == "plugin-document"
    assert created["installed"] is True
    assert created["enabled"] is True
    assert created["create"] is True
    assert created["edit"] is True
    assert created["entries_stay"] is True
    assert created["bytes_readable"] is True
    assert created["copy_stays"] is True
    assert created["move_stays"] is True
    assert created["joins"] is False
    assert created["stored"] is False
    assert _rows(conn) == [ON]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_type_gate)")
    ]
    assert names == [
        "kind",
        "plugin_id",
        "definition_id",
        "installed",
        "enabled",
        "owner_plugin_id",
        "create",
        "edit",
        "entries_stay",
        "bytes_readable",
        "copy_stays",
        "move_stays",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_inventory_type_gate"]


def test_the_three_install_states_are_rows() -> None:
    conn = _private()
    _save(conn)
    present = _save(conn, **_off())
    assert present["installed"] is True
    assert present["enabled"] is False
    assert present["create"] is False
    assert present["edit"] is False
    assert present["entries_stay"] is True
    assert present["bytes_readable"] is True
    assert present["copy_stays"] is True
    assert present["move_stays"] is True
    absent = _save(conn, **_off(installed=False))
    assert absent["installed"] is False
    assert absent["enabled"] is False
    assert absent["create"] is False
    assert absent["edit"] is False
    spaced = _save(conn, plugin_id=" ", owner_plugin_id=" ")
    assert spaced["plugin_id"] == " "
    assert spaced["owner_plugin_id"] == " "
    named = _save(conn, definition_id=" ")
    assert named["definition_id"] == " "
    other = _save(
        conn,
        plugin_id="plugin-other",
        owner_plugin_id="plugin-other",
    )
    assert other["plugin_id"] == "plugin-other"
    assert other["owner_plugin_id"] == "plugin-other"
    defined = _save(conn, definition_id="def-other")
    assert defined["definition_id"] == "def-other"
    assert defined["stored"] is False
    assert _rows(conn) == [
        (
            "inventory_type_gate",
            " ",
            "def-document",
            1,
            1,
            " ",
            1,
            1,
            1,
            1,
            1,
            1,
            1,
            1,
        ),
        (
            "inventory_type_gate",
            "plugin-document",
            " ",
            1,
            1,
            "plugin-document",
            1,
            1,
            1,
            1,
            1,
            1,
            1,
            1,
        ),
        ABSENT,
        PRESENT,
        ON,
        (
            "inventory_type_gate",
            "plugin-document",
            "def-other",
            1,
            1,
            "plugin-document",
            1,
            1,
            1,
            1,
            1,
            1,
            1,
            1,
        ),
        (
            "inventory_type_gate",
            "plugin-other",
            "def-document",
            1,
            1,
            "plugin-other",
            1,
            1,
            1,
            1,
            1,
            1,
            1,
            1,
        ),
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"plugin_id": "plugin-other"}, "different_plugin"),
        ({"owner_plugin_id": "plugin-other"}, "different_plugin"),
        (_off(installed=False, enabled=True), "not_installed"),
        ({"installed": "yes"}, "not_installed"),
        ({"installed": 1}, "not_installed"),
        ({"enabled": "on"}, "plugin_off"),
        ({"enabled": 1}, "plugin_off"),
        (_off(create=True), "plugin_off"),
        (_off(edit=True), "plugin_off"),
        (_off(installed=False, create=True), "plugin_off"),
        ({"create": False}, "not_restored"),
        ({"edit": False}, "not_restored"),
        ({"create": False, "edit": False}, "not_restored"),
        ({"create": "yes"}, "plugin_off"),
        ({"edit": 1}, "plugin_off"),
        ({"entries_stay": False}, "entries_stay"),
        ({"entries_stay": 0}, "entries_stay"),
        ({"bytes_readable": False}, "bytes_stay"),
        ({"bytes_readable": "gate-secret"}, "bytes_stay"),
        ({"copy_stays": False}, "copy_stays"),
        ({"move_stays": False}, "move_stays"),
        ({"plugin_id": ""}, "id_missing"),
        ({"definition_id": None}, "id_missing"),
        ({"owner_plugin_id": ""}, "id_missing"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(gated.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "gate-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(gated.ObservationError) as caught:
        live.store_inventory_type_gate(
            None,
            plugin_id="plugin-document",
            definition_id="def-document",
            owner_plugin_id="plugin-document",
            installed=True,
            enabled=True,
            entries_stay=True,
            bytes_readable=True,
            copy_stays=True,
            move_stays=True,
            create=True,
            edit=True,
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


def test_a_missing_owner_still_records_as_that_plugin() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["owner_plugin_id"]

    created = _with(conn, drop)
    assert "owner_plugin_id" not in created
    assert _rows(conn) == [ON]


def test_a_missing_create_still_records_as_that_bit() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["create"]

    created = _with(conn, drop)
    assert "create" not in created
    off = _with(conn, drop, **_off())
    assert "create" not in off
    assert _rows(conn) == [PRESENT, ON]


def test_a_missing_edit_still_records_as_that_bit() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["edit"]

    created = _with(conn, drop)
    assert "edit" not in created
    off = _with(conn, drop, **_off())
    assert "edit" not in off
    assert _rows(conn) == [PRESENT, ON]


def test_a_missing_stay_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for name in ("entries_stay", "bytes_readable", "copy_stays", "move_stays"):
            del result[name]

    created = _with(conn, drop)
    assert "entries_stay" not in created
    assert "bytes_readable" not in created
    assert "copy_stays" not in created
    assert "move_stays" not in created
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

    def owner(result: dict[str, object]) -> None:
        result["owner_plugin_id"] = "plugin-other"

    _mutate(conn, owner)

    def owned(result: dict[str, object]) -> None:
        result["owner_plugin_id"] = _Text("plugin-document")

    _mutate(conn, owned)

    def turned(result: dict[str, object]) -> None:
        result["installed"] = False
        result["enabled"] = True

    _mutate(conn, turned)

    def counted(result: dict[str, object]) -> None:
        result["installed"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []
    assert "plugin-other" not in repr(_rows(conn))


def test_a_create_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def stayed(result: dict[str, object]) -> None:
        result["create"] = False

    _mutate(conn, stayed)

    def counted(result: dict[str, object]) -> None:
        result["create"] = 1

    _mutate(conn, counted)

    def offered(result: dict[str, object]) -> None:
        result["create"] = True

    _mutate(conn, offered, **_off())
    assert _tables(conn) == []


def test_an_edit_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def stayed(result: dict[str, object]) -> None:
        result["edit"] = False

    _mutate(conn, stayed)

    def counted(result: dict[str, object]) -> None:
        result["edit"] = "gate-secret"

    _mutate(conn, counted)

    def offered(result: dict[str, object]) -> None:
        result["edit"] = True

    _mutate(conn, offered, **_off())
    assert _tables(conn) == []
    assert "gate-secret" not in repr(_rows(conn))


def test_a_stay_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()

    def entries(result: dict[str, object]) -> None:
        result["entries_stay"] = False

    _mutate(conn, entries)

    def readable(result: dict[str, object]) -> None:
        result["bytes_readable"] = 1

    _mutate(conn, readable)

    def copied(result: dict[str, object]) -> None:
        result["copy_stays"] = "gate-secret"

    _mutate(conn, copied)

    def moved(result: dict[str, object]) -> None:
        result["move_stays"] = False

    _mutate(conn, moved)
    assert _tables(conn) == []
    assert "gate-secret" not in repr(_rows(conn))


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "inventory_document"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("inventory_type_gate")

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
        INSERT INTO live_inventory_type_gate ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_bit_for_the_same_four_is_history_rewrite() -> None:
    for index, planted_bit in (
        (5, "plugin-other"),
        (6, 0),
        (7, 0),
        (8, 0),
        (9, 0),
        (10, 0),
        (11, 0),
    ):
        conn = _private()
        planted = list(ON)
        planted[index] = planted_bit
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
    assert again["create"] is True
    assert again["edit"] is True
    assert again["enabled"] is True
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_inventory_type_gate SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_type_gate")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
