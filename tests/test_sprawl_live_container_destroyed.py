"""A container destroy is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_container as container  # noqa: E402
import sprawl_live_container_destroyed as live  # noqa: E402


class _Text(str):
    pass


_PLANTED = (
    "destroy_contents",
    "next_location",
    "item_id",
    "content_owner_id",
    "event",
    "location_type",
    "location_ref",
)


def _row(
    *,
    container_id: str = "bag-1",
    contents_location: str = "lost",
    contents_exist: int = 1,
) -> tuple[object, ...]:
    return (
        "container_destroyed",
        container_id,
        contents_location,
        contents_exist,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, container_id, contents_location, contents_exist, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "container_id": "bag-1",
        "destroy_contents": False,
        "next_location": "lost",
    }
    fields.update(overrides)
    return live.store_container_destroyed(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_container_destroyed'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_container_destroyed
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
    original = live.check_container_destroyed

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_container_destroyed = wrapped
    try:
        with pytest.raises(container.ItemContainerError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_container_destroyed = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_container_destroyed

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_container_destroyed = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_container_destroyed = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_container_destroyed)")
    ]


def test_a_destroy_keeps_the_contents() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "container_destroyed"
    assert created["container_id"] == "bag-1"
    assert created["contents_exist"] is True
    assert created["contents_location"] == "lost"
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "event" not in created
    assert "destroy_contents" not in created
    assert "next_location" not in created
    assert "item_id" not in created
    assert "content_owner_id" not in created
    assert "location_type" not in created
    assert "location_ref" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "container_id",
        "contents_location",
        "contents_exist",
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
        "destroy_contents",
        "next_location",
        "item_id",
        "content_owner_id",
        "location_type",
        "location_ref",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_container_destroyed"]
    source = inspect.getsource(live)
    assert "store_container_moved(" not in source
    assert "import sprawl_live_container_moved" not in source
    assert "check_container_moved(" not in source
    assert "check_stack_split(" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, container_id="bag-2")
    _save(conn, next_location="unknown")
    assert _rows(conn) == sorted(
        [
            ON,
            _row(container_id="bag-2"),
            _row(contents_location="unknown"),
        ]
    )


def test_a_whitespace_id_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, container_id=" ")
    assert created["container_id"] == " "
    assert created["contents_location"] == "lost"
    assert created["contents_exist"] is True
    assert _rows(conn) == [_row(container_id=" ")]


def test_a_destroy_the_check_accepts_still_records() -> None:
    conn = _private()
    original = live.check_container_destroyed

    def wrapped(**kwargs: object) -> dict[str, object]:
        fields = dict(kwargs)
        fields["destroy_contents"] = False
        return original(**fields)

    live.check_container_destroyed = wrapped
    try:
        created = _save(conn, destroy_contents=True)
    finally:
        live.check_container_destroyed = original
    assert created["container_id"] == "bag-1"
    assert created["contents_location"] == "lost"
    assert created["contents_exist"] is True
    assert "destroy_contents" not in created
    assert _rows(conn) == [ON]
    assert "destroy_contents" not in _names(conn)


def test_a_location_outside_the_set_still_records() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["contents_location"] = "room-9"

    created = _with(conn, named)
    assert created["contents_location"] == "room-9"
    assert created["contents_exist"] is True
    assert created["container_id"] == "bag-1"
    assert _rows(conn) == sorted([ON, _row(contents_location="room-9")])


def test_a_whitespace_location_is_its_own_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["contents_location"] = " "

    created = _with(conn, named)
    assert created["contents_location"] == " "
    assert created["container_id"] == "bag-1"
    assert _rows(conn) == [_row(contents_location=" ")]


def test_a_value_that_is_not_true_still_records() -> None:
    for value in (False, None, 0, "no"):
        conn = _private()
        created = _save(conn, destroy_contents=value)
        assert created["contents_exist"] is True
        assert created["contents_location"] == "lost"
        assert "destroy_contents" not in created
        assert _rows(conn) == [ON]


def test_refusals_do_not_write() -> None:
    cases = (
        ({"container_id": ""}, "id_missing"),
        ({"container_id": None}, "id_missing"),
        ({"container_id": _Text("bag-1")}, "id_missing"),
        ({"container_id": _Text("destroyed-secret")}, "id_missing"),
        ({"destroy_contents": True}, "contents_destroyed"),
        ({"next_location": None}, "bad_location"),
        ({"next_location": 9}, "bad_location"),
        ({"next_location": _Text("lost")}, "bad_location"),
        ({"next_location": _Text("destroyed-secret")}, "bad_location"),
        ({"next_location": ""}, "bad_location"),
        ({"next_location": " "}, "bad_location"),
        ({"next_location": "room"}, "bad_location"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(container.ItemContainerError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "destroyed-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(container.ItemContainerError) as caught:
        live.store_container_destroyed(
            None,
            container_id="bag-1",
            destroy_contents=False,
            next_location="lost",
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


def test_a_missing_exist_bit_still_records_as_true() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["contents_exist"]

    created = _with(conn, named)
    assert "contents_exist" not in created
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
    for field in ("container_id", "contents_location", "kind"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_missing_location_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["contents_location"]

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_empty_location_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["contents_location"] = ""

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_location_whose_type_is_not_str_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["contents_location"] = 9

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_exist_bit_that_is_not_true_is_history_rewrite() -> None:
    for value in (False, 1, None, "true"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["contents_exist"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "container_moved"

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
        INSERT INTO live_container_destroyed ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_exist_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[3] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_two_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, destroy_contents=0)
    assert "stored" not in again
    assert again["contents_location"] == "lost"
    assert again["contents_exist"] is True
    assert "destroy_contents" not in again
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_container_destroyed SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_container_destroyed")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
