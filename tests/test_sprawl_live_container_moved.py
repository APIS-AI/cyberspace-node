"""A container move is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_container as container  # noqa: E402
import sprawl_live_container_moved as live  # noqa: E402


class _Text(str):
    pass


_PLANTED = (
    "rewrite_contents",
    "item_id",
    "content_owner_id",
    "event",
)


def _row(
    *,
    container_id: str = "bag-1",
    location_ref: str = "bag-1",
    location_type: str = "container",
    contents_records_unchanged: int = 1,
) -> tuple[object, ...]:
    return (
        "container_moved",
        container_id,
        location_ref,
        location_type,
        contents_records_unchanged,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, container_id, location_ref, location_type,
    contents_records_unchanged, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "container_id": "bag-1",
        "rewrite_contents": False,
    }
    fields.update(overrides)
    return live.store_container_moved(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_container_moved'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_container_moved
            """
        )
    ]
    return sorted(found_rows)


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_container_moved

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_container_moved = wrapped
    try:
        with pytest.raises(container.ItemContainerError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_container_moved = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_container_moved

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_container_moved = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_container_moved = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_container_moved)")
    ]


def test_a_move_leaves_the_content_records() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "container_moved"
    assert created["container_id"] == "bag-1"
    assert created["location_type"] == "container"
    assert created["location_ref"] == "bag-1"
    assert created["contents_records_unchanged"] is True
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "event" not in created
    assert "rewrite_contents" not in created
    assert "item_id" not in created
    assert "content_owner_id" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "container_id",
        "location_ref",
        "location_type",
        "contents_records_unchanged",
        "accepted",
        "readable",
    ]
    for name in (
        "joins",
        "holds_sol",
        "writes_balance",
        "balance",
        "fee",
        "event",
        "rewrite_contents",
        "item_id",
        "content_owner_id",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_container_moved"]
    source = inspect.getsource(live)
    assert "store_container_remove(" not in source
    assert "import sprawl_live_container_remove" not in source
    assert "check_container_remove(" not in source
    assert "check_container_destroyed(" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, container_id="bag-2")
    assert _rows(conn) == sorted(
        [
            ON,
            _row(container_id="bag-2", location_ref="bag-2"),
        ]
    )


def test_a_whitespace_id_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, container_id=" ")
    assert created["container_id"] == " "
    assert created["location_ref"] == " "
    assert created["contents_records_unchanged"] is True
    assert _rows(conn) == [_row(container_id=" ", location_ref=" ")]


def test_a_rewrite_the_check_accepts_still_records() -> None:
    conn = _private()
    original = live.check_container_moved

    def wrapped(**kwargs: object) -> dict[str, object]:
        fields = dict(kwargs)
        fields["rewrite_contents"] = False
        return original(**fields)

    live.check_container_moved = wrapped
    try:
        created = _save(conn, rewrite_contents=True)
    finally:
        live.check_container_moved = original
    assert created["container_id"] == "bag-1"
    assert created["location_ref"] == "bag-1"
    assert created["contents_records_unchanged"] is True
    assert "rewrite_contents" not in created
    assert _rows(conn) == [ON]
    assert "rewrite_contents" not in _names(conn)


def test_a_ref_that_is_not_the_container_still_records() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["location_ref"] = "room-9"

    created = _with(conn, named)
    assert created["location_ref"] == "room-9"
    assert created["location_type"] == "container"
    assert created["container_id"] == "bag-1"
    assert created["contents_records_unchanged"] is True
    assert _rows(conn) == sorted([ON, _row(location_ref="room-9")])


def test_a_whitespace_ref_is_its_own_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["location_ref"] = " "

    created = _with(conn, named)
    assert created["location_ref"] == " "
    assert created["container_id"] == "bag-1"
    assert _rows(conn) == [_row(location_ref=" ")]


def test_a_value_that_is_not_true_still_records() -> None:
    for value in (False, None, 0, "no"):
        conn = _private()
        created = _save(conn, rewrite_contents=value)
        assert created["contents_records_unchanged"] is True
        assert "rewrite_contents" not in created
        assert _rows(conn) == [ON]


def test_refusals_do_not_write() -> None:
    cases = (
        ({"container_id": ""}, "id_missing"),
        ({"container_id": None}, "id_missing"),
        ({"container_id": _Text("bag-1")}, "id_missing"),
        ({"container_id": _Text("moved-secret")}, "id_missing"),
        ({"rewrite_contents": True}, "contents_rewritten"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(container.ItemContainerError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "moved-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(container.ItemContainerError) as caught:
        live.store_container_moved(
            None,
            container_id="bag-1",
            rewrite_contents=False,
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, named)
    assert "kind" not in created
    assert _rows(conn) == [ON]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "accepted" not in created
    assert _rows(conn) == [ON]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "readable" not in created
    assert _rows(conn) == [ON]


def test_a_missing_location_type_still_records_as_container() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["location_type"]

    created = _with(conn, named)
    assert "location_type" not in created
    assert _rows(conn) == [ON]


def test_a_missing_unchanged_bit_still_records_as_true() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["contents_records_unchanged"]

    created = _with(conn, named)
    assert "contents_records_unchanged" not in created
    assert _rows(conn) == [ON]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "joins" not in created
    assert _rows(conn) == [ON]
    assert "joins" not in _names(conn)


def test_a_false_joins_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = False

    created = _with(conn, named)
    assert created["joins"] is False
    assert _rows(conn) == [ON]
    assert "joins" not in _names(conn)


def test_a_missing_id_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["container_id"]

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["container_id"] = ""

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in ("container_id", "location_ref", "kind", "location_type"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_missing_ref_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["location_ref"]

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_empty_ref_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["location_ref"] = ""

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_ref_whose_type_is_not_str_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["location_ref"] = 9

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_bad_location_type_on_the_return_is_history_rewrite() -> None:
    for place in ("", "avatar_inventory", "room_environment", "booth"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = place) -> None:
            result["location_type"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_unchanged_bit_that_is_not_true_is_history_rewrite() -> None:
    for value in (False, 1, None, "true"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["contents_records_unchanged"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "container_remove"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    for value in (True, 0, None):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["joins"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_true_balance_flag_is_history_rewrite() -> None:
    for name in ("holds_sol", "writes_balance"):
        conn = _private()

        def named(result: dict[str, object], planted: str = name) -> None:
            result[planted] = True

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_planted_field_is_history_rewrite() -> None:
    for name in _PLANTED:
        conn = _private()

        def named(result: dict[str, object], planted: str = name) -> None:
            result[planted] = "kept"

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_null_planted_field_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        for field in _PLANTED:
            result[field] = None

    created = _with(conn, named)
    for field in _PLANTED:
        assert created[field] is None
    assert _rows(conn) == [ON]
    names = _names(conn)
    for field in _PLANTED:
        assert field not in names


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
    assert "closed" not in _names(conn)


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
    assert "stores" not in _names(conn)


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_container_moved ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_type_or_unchanged_bit_is_history_rewrite() -> None:
    for index, planted_bit in (
        (3, "avatar_inventory"),
        (4, 0),
    ):
        conn = _private()
        planted = list(ON)
        planted[index] = planted_bit
        before = _plant(conn, planted)
        _mutate(conn, lambda result: None)
        assert "\n".join(conn.iterdump()) == before
        assert _rows(conn) == [tuple(planted)]


def test_the_same_two_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, rewrite_contents=0)
    assert "stored" not in again
    assert again["location_ref"] == "bag-1"
    assert again["contents_records_unchanged"] is True
    assert "rewrite_contents" not in again
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_container_moved SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_container_moved")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
