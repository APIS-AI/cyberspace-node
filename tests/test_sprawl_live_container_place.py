"""A container place is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_container as container  # noqa: E402
import sprawl_live_container_place as live  # noqa: E402


class _Text(str):
    pass


_PLANTED = (
    "definition_type",
    "held_count",
    "capacity",
    "allowed_types",
    "item_definition_type",
    "is_locked",
    "ancestor_ids",
    "max_nesting_depth",
)


def _row(
    *,
    item_id: str = "item-1",
    container_id: str = "bag-1",
    content_owner_id: str = "owner-content",
    container_owner_id: str = "owner-bag",
    location_ref: str = "bag-1",
    event: str = "item.placed_in_container",
    location_type: str = "container",
) -> tuple[object, ...]:
    return (
        "container_place",
        item_id,
        container_id,
        content_owner_id,
        container_owner_id,
        location_ref,
        event,
        location_type,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, container_id, content_owner_id, container_owner_id,
    location_ref, event, location_type, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "container_id": "bag-1",
        "content_owner_id": "owner-content",
        "container_owner_id": "owner-bag",
        "definition_type": "container",
        "held_count": 1,
        "capacity": 2,
        "allowed_types": ["material"],
        "item_definition_type": "material",
        "is_locked": False,
        "ancestor_ids": ["outer-1"],
        "max_nesting_depth": 2,
    }
    fields.update(overrides)
    return live.store_container_place(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_container_place'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_container_place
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
    original = live.check_container_place

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_container_place = wrapped
    try:
        with pytest.raises(container.ItemContainerError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_container_place = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_container_place

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_container_place = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_container_place = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_container_place)")
    ]


def test_a_place_keeps_the_content_owner() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "container_place"
    assert created["event"] == "item.placed_in_container"
    assert created["item_id"] == "item-1"
    assert created["container_id"] == "bag-1"
    assert created["content_owner_id"] == "owner-content"
    assert created["container_owner_id"] == "owner-bag"
    assert created["content_owner_id"] != created["container_owner_id"]
    assert created["location_type"] == "container"
    assert created["location_ref"] == "bag-1"
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "definition_type" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "item_id",
        "container_id",
        "content_owner_id",
        "container_owner_id",
        "location_ref",
        "event",
        "location_type",
        "accepted",
        "readable",
    ]
    for name in (
        "joins",
        "holds_sol",
        "writes_balance",
        "balance",
        "fee",
        "definition_type",
        "held_count",
        "capacity",
        "allowed_types",
        "is_locked",
        "ancestor_ids",
        "max_nesting_depth",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_container_place"]
    source = inspect.getsource(live)
    assert "store_node_return(" not in source
    assert "import sprawl_live_node_return" not in source
    assert "check_node_return(" not in source
    assert "check_container_remove(" not in source
    assert "sprawl_node_runtime" not in source


def test_an_open_bag_still_records() -> None:
    conn = _private()
    created = _save(
        conn,
        held_count=40,
        capacity=None,
        allowed_types=None,
        item_definition_type="document",
        ancestor_ids=[],
        max_nesting_depth=1,
    )
    assert created["content_owner_id"] == "owner-content"
    assert created["location_type"] == "container"
    assert created["location_ref"] == "bag-1"
    assert created["event"] == "item.placed_in_container"
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert _rows(conn) == [ON]


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-2")
    _save(conn, container_id="bag-2")
    _save(conn, content_owner_id="owner-2")
    _save(conn, container_owner_id="owner-2")
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id="item-2"),
            _row(container_id="bag-2", location_ref="bag-2"),
            _row(content_owner_id="owner-2"),
            _row(container_owner_id="owner-2"),
        ]
    )


def test_a_whitespace_id_is_its_own_row() -> None:
    conn = _private()
    _save(conn, item_id=" ")
    _save(conn, container_id=" ")
    _save(conn, content_owner_id=" ")
    _save(conn, container_owner_id=" ")
    assert _rows(conn) == sorted(
        [
            _row(item_id=" "),
            _row(container_id=" ", location_ref=" "),
            _row(content_owner_id=" "),
            _row(container_owner_id=" "),
        ]
    )


def test_a_self_nest_the_check_refuses_still_records() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["item_id"] = "bag-1"

    created = _with(conn, named)
    assert created["item_id"] == "bag-1"
    assert created["container_id"] == "bag-1"
    assert created["content_owner_id"] == "owner-content"
    assert _rows(conn) == sorted([ON, _row(item_id="bag-1")])


def test_a_ref_that_is_not_the_container_still_records() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["location_ref"] = "room-9"

    created = _with(conn, named)
    assert created["location_ref"] == "room-9"
    assert created["location_type"] == "container"
    assert created["container_id"] == "bag-1"
    assert _rows(conn) == sorted([ON, _row(location_ref="room-9")])


def test_a_whitespace_ref_is_its_own_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["location_ref"] = " "

    created = _with(conn, named)
    assert created["location_ref"] == " "
    assert _rows(conn) == [_row(location_ref=" ")]


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"container_id": ""}, "id_missing"),
        ({"container_id": None}, "id_missing"),
        ({"content_owner_id": ""}, "id_missing"),
        ({"content_owner_id": _Text("owner-content")}, "id_missing"),
        ({"container_owner_id": ""}, "id_missing"),
        ({"container_owner_id": None}, "id_missing"),
        ({"definition_type": "material"}, "not_container"),
        ({"definition_type": ""}, "not_container"),
        ({"definition_type": "place-secret"}, "not_container"),
        ({"definition_type": _Text("container")}, "not_container"),
        ({"is_locked": True}, "locked"),
        ({"item_id": "bag-1", "container_id": "bag-1"}, "self_nest"),
        (
            {"ancestor_ids": ["outer-1", "bag-1"], "max_nesting_depth": 4},
            "cycle",
        ),
        ({"ancestor_ids": "outer-1"}, "bad_chain"),
        ({"ancestor_ids": ["outer-1", 2]}, "bad_chain"),
        ({"max_nesting_depth": 0}, "bad_depth"),
        ({"max_nesting_depth": True}, "bad_depth"),
        (
            {"ancestor_ids": ["outer-1"], "max_nesting_depth": 1},
            "too_deep",
        ),
        ({"held_count": 2, "capacity": 2}, "over_capacity"),
        ({"held_count": 0, "capacity": 0}, "over_capacity"),
        ({"held_count": -1, "capacity": 2}, "over_capacity"),
        ({"capacity": -1}, "over_capacity"),
        ({"held_count": "1"}, "over_capacity"),
        ({"capacity": "2"}, "over_capacity"),
        (
            {"allowed_types": ["material"], "item_definition_type": "document"},
            "type_refused",
        ),
        ({"allowed_types": "material"}, "type_refused"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(container.ItemContainerError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "place-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(container.ItemContainerError) as caught:
        live.store_container_place(
            None,
            item_id="item-1",
            container_id="bag-1",
            content_owner_id="owner-content",
            container_owner_id="owner-bag",
            definition_type="container",
            held_count=1,
            capacity=2,
            allowed_types=["material"],
            item_definition_type="material",
            is_locked=False,
            ancestor_ids=["outer-1"],
            max_nesting_depth=2,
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


def test_a_missing_location_type_still_records_as_container() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["location_type"]

    created = _with(conn, named)
    assert "location_type" not in created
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
    for field in (
        "item_id",
        "container_id",
        "content_owner_id",
        "container_owner_id",
    ):
        conn = _private()

        def named(result: dict[str, object], dropped: str = field) -> None:
            del result[dropped]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "container_id",
        "content_owner_id",
        "container_owner_id",
    ):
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
        "container_owner_id",
        "location_ref",
        "kind",
        "event",
        "location_type",
    ):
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


def test_a_wrong_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = "item.removed_from_container"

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
        INSERT INTO live_container_place ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_or_location_type_is_history_rewrite() -> None:
    for index, planted_bit in (
        (6, "item.removed_from_container"),
        (7, "avatar_inventory"),
    ):
        conn = _private()
        planted = list(ON)
        planted[index] = planted_bit
        before = _plant(conn, planted)
        _mutate(conn, lambda result: None)
        assert "\n".join(conn.iterdump()) == before
        assert _rows(conn) == [tuple(planted)]


def test_the_same_five_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(
        conn,
        held_count=40,
        capacity=None,
        allowed_types=None,
        item_definition_type="document",
        ancestor_ids=[],
        max_nesting_depth=1,
    )
    assert "stored" not in again
    assert again["event"] == "item.placed_in_container"
    assert again["content_owner_id"] == "owner-content"
    assert again["location_ref"] == "bag-1"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_container_place SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_container_place")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
