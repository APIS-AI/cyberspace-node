"""A container remove is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_container as container  # noqa: E402
import sprawl_live_container_remove as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    item_id: str = "item-1",
    container_id: str = "bag-1",
    content_owner_id: str = "owner-content",
    event: str = "item.removed_from_container",
) -> tuple[object, ...]:
    return (
        "container_remove",
        item_id,
        container_id,
        content_owner_id,
        event,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, container_id, content_owner_id, event, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "container_id": "bag-1",
        "content_owner_id": "owner-content",
        "owner_changed": False,
    }
    fields.update(overrides)
    return live.store_container_remove(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_container_remove'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_container_remove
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
    original = live.check_container_remove

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_container_remove = wrapped
    try:
        with pytest.raises(container.ItemContainerError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_container_remove = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_container_remove

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_container_remove = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_container_remove = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_container_remove)")
    ]


def test_a_remove_keeps_the_content_owner() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "container_remove"
    assert created["event"] == "item.removed_from_container"
    assert created["item_id"] == "item-1"
    assert created["container_id"] == "bag-1"
    assert created["content_owner_id"] == "owner-content"
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "owner_changed" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "item_id",
        "container_id",
        "content_owner_id",
        "event",
        "accepted",
        "readable",
    ]
    for name in (
        "joins",
        "holds_sol",
        "writes_balance",
        "balance",
        "fee",
        "owner_changed",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_container_remove"]
    source = inspect.getsource(live)
    assert "store_container_place(" not in source
    assert "import sprawl_live_container_place" not in source
    assert "check_container_place(" not in source
    assert "check_container_moved(" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-2")
    _save(conn, container_id="bag-2")
    _save(conn, content_owner_id="owner-2")
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id="item-2"),
            _row(container_id="bag-2"),
            _row(content_owner_id="owner-2"),
        ]
    )


def test_a_whitespace_id_is_its_own_row() -> None:
    conn = _private()
    _save(conn, item_id=" ")
    _save(conn, container_id=" ")
    _save(conn, content_owner_id=" ")
    assert _rows(conn) == sorted(
        [
            _row(item_id=" "),
            _row(container_id=" "),
            _row(content_owner_id=" "),
        ]
    )


def test_owner_changed_true_the_check_accepts_still_records() -> None:
    conn = _private()
    original = live.check_container_remove

    def wrapped(**kwargs: object) -> dict[str, object]:
        fields = dict(kwargs)
        fields["owner_changed"] = False
        return original(**fields)

    live.check_container_remove = wrapped
    try:
        created = _save(conn, owner_changed=True)
    finally:
        live.check_container_remove = original
    assert created["content_owner_id"] == "owner-content"
    assert created["event"] == "item.removed_from_container"
    assert "owner_changed" not in created
    assert _rows(conn) == [ON]
    assert "owner_changed" not in _names(conn)


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"container_id": ""}, "id_missing"),
        ({"container_id": None}, "id_missing"),
        ({"content_owner_id": ""}, "id_missing"),
        ({"content_owner_id": _Text("owner-content")}, "id_missing"),
        ({"owner_changed": True}, "ownership_changed"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(container.ItemContainerError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "remove-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(container.ItemContainerError) as caught:
        live.store_container_remove(
            None,
            item_id="item-1",
            container_id="bag-1",
            content_owner_id="owner-content",
            owner_changed=False,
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


def test_a_missing_event_still_records_as_that_string() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["event"]

    created = _with(conn, named)
    assert "event" not in created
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
    for field in ("item_id", "container_id", "content_owner_id"):
        conn = _private()

        def named(result: dict[str, object], dropped: str = field) -> None:
            del result[dropped]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in ("item_id", "container_id", "content_owner_id"):
        conn = _private()

        def named(result: dict[str, object], blank: str = field) -> None:
            result[blank] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "container_id",
        "content_owner_id",
        "kind",
        "event",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = "item.placed_in_container"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "container_place"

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


def test_a_planted_owner_changed_is_history_rewrite() -> None:
    for planted in (True, False, "kept"):
        conn = _private()

        def named(result: dict[str, object], value: object = planted) -> None:
            result["owner_changed"] = value

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_null_owner_changed_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["owner_changed"] = None

    created = _with(conn, named)
    assert created["owner_changed"] is None
    assert _rows(conn) == [ON]
    assert "owner_changed" not in _names(conn)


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
        INSERT INTO live_container_remove ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[4] = "item.placed_in_container"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_three_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, owner_changed=0)
    assert "stored" not in again
    assert again["event"] == "item.removed_from_container"
    assert again["content_owner_id"] == "owner-content"
    assert "owner_changed" not in again
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_container_remove SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_container_remove")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
