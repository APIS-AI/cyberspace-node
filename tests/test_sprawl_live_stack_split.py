"""A stack split is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_stack as stack  # noqa: E402
import sprawl_live_stack_split as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    item_id: str = "item-1",
    new_item_id: str = "item-2",
    definition_id: str = "def-token",
    owner_subject_id: str = "owner-1",
    definition_type: str = "service_token",
    quantity: int = 5,
    left: int = 2,
    right: int = 3,
    event: str = "item.quantity_split",
) -> tuple[object, ...]:
    return (
        "quantity_split",
        item_id,
        new_item_id,
        definition_id,
        owner_subject_id,
        definition_type,
        quantity,
        left,
        right,
        event,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, new_item_id, definition_id, owner_subject_id,
    definition_type, quantity, left, right, event, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "new_item_id": "item-2",
        "definition_id": "def-token",
        "owner_subject_id": "owner-1",
        "is_fungible": True,
        "quantity": 5,
        "left": 2,
        "right": 3,
        "definition_type": "service_token",
    }
    fields.update(overrides)
    return live.store_stack_split(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stack_split'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stack_split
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
    original = live.check_stack_split

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stack_split = wrapped
    try:
        with pytest.raises(stack.ItemStackError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stack_split = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stack_split

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stack_split = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stack_split = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_stack_split)")
    ]


def test_a_split_keeps_the_owner_and_the_definition() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "quantity_split"
    assert created["event"] == "item.quantity_split"
    assert created["item_id"] == "item-1"
    assert created["new_item_id"] == "item-2"
    assert created["definition_id"] == "def-token"
    assert created["owner_subject_id"] == "owner-1"
    assert created["definition_type"] == "service_token"
    assert created["quantity"] == 5
    assert created["left"] == 2
    assert created["right"] == 3
    assert created["left"] + created["right"] == created["quantity"]
    assert created["credit_is_balance"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "is_fungible" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "item_id",
        "new_item_id",
        "definition_id",
        "owner_subject_id",
        "definition_type",
        "quantity",
        "left",
        "right",
        "event",
        "accepted",
        "readable",
    ]
    for name in _names(conn):
        assert "balance" not in name
        assert "lamport" not in name
        assert "fee" not in name
    for name in (
        "joins",
        "holds_sol",
        "writes_balance",
        "credit_is_balance",
        "balance",
        "fee",
        "is_fungible",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_stack_split"]
    source = inspect.getsource(live)
    assert "store_container_destroyed(" not in source
    assert "import sprawl_live_container_destroyed" not in source
    assert "check_container_destroyed(" not in source
    assert "check_stack_merge(" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-3", new_item_id="item-4")
    _save(conn, new_item_id="item-9")
    _save(conn, definition_id="def-2")
    _save(conn, owner_subject_id="owner-2")
    _save(conn, definition_type="material")
    _save(conn, quantity=4, left=1, right=3)
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id="item-3", new_item_id="item-4"),
            _row(new_item_id="item-9"),
            _row(definition_id="def-2"),
            _row(owner_subject_id="owner-2"),
            _row(definition_type="material"),
            _row(quantity=4, left=1, right=3),
        ]
    )


def test_a_whitespace_id_is_its_own_row() -> None:
    conn = _private()
    _save(conn, item_id=" ")
    _save(conn, new_item_id=" ")
    _save(conn, definition_id=" ")
    _save(conn, owner_subject_id=" ")
    _save(conn, definition_type=" ")
    assert _rows(conn) == sorted(
        [
            _row(item_id=" "),
            _row(new_item_id=" "),
            _row(definition_id=" "),
            _row(owner_subject_id=" "),
            _row(definition_type=" "),
        ]
    )


def test_the_same_item_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["new_item_id"] = result["item_id"]

    created = _with(conn, named)
    assert created["item_id"] == "item-1"
    assert created["new_item_id"] == "item-1"
    assert created["event"] == "item.quantity_split"
    assert _rows(conn) == sorted([ON, _row(new_item_id="item-1")])


def test_a_sum_that_is_not_the_quantity_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["quantity"] = 9

    created = _with(conn, named)
    assert created["quantity"] == 9
    assert created["left"] + created["right"] != created["quantity"]
    assert _rows(conn) == sorted([ON, _row(quantity=9)])


def test_a_part_below_one_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["left"] = 0

    created = _with(conn, named)
    assert created["left"] == 0
    assert _rows(conn) == sorted([ON, _row(left=0)])

    def lower(result: dict[str, object]) -> None:
        result["right"] = -1

    created = _with(conn, lower)
    assert created["right"] == -1
    assert _rows(conn) == sorted([ON, _row(left=0), _row(right=-1)])


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"item_id": _Text("split-secret")}, "id_missing"),
        ({"new_item_id": ""}, "id_missing"),
        ({"new_item_id": None}, "id_missing"),
        ({"new_item_id": _Text("item-2")}, "id_missing"),
        ({"definition_id": ""}, "id_missing"),
        ({"definition_id": None}, "id_missing"),
        ({"definition_id": _Text("def-token")}, "id_missing"),
        ({"owner_subject_id": ""}, "id_missing"),
        ({"owner_subject_id": None}, "id_missing"),
        ({"owner_subject_id": _Text("owner-1")}, "id_missing"),
        ({"definition_type": ""}, "id_missing"),
        ({"definition_type": None}, "id_missing"),
        ({"definition_type": _Text("service_token")}, "id_missing"),
        ({"new_item_id": "item-1"}, "same_item"),
        ({"is_fungible": False}, "not_fungible"),
        ({"is_fungible": 1}, "bad_fungible"),
        ({"is_fungible": None}, "bad_fungible"),
        ({"is_fungible": "yes"}, "bad_fungible"),
        ({"quantity": True}, "bad_split"),
        ({"quantity": False}, "bad_split"),
        ({"quantity": "5"}, "bad_split"),
        ({"quantity": None}, "bad_split"),
        ({"left": True}, "bad_split"),
        ({"left": 0}, "bad_split"),
        ({"left": -1}, "bad_split"),
        ({"right": 0}, "bad_split"),
        ({"right": None}, "bad_split"),
        ({"quantity": 4}, "bad_split"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(stack.ItemStackError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "split-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(stack.ItemStackError) as caught:
        live.store_stack_split(
            None,
            item_id="item-1",
            new_item_id="item-2",
            definition_id="def-token",
            owner_subject_id="owner-1",
            is_fungible=True,
            quantity=5,
            left=2,
            right=3,
            definition_type="service_token",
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


def test_a_missing_credit_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["credit_is_balance"]

    created = _with(conn, named)
    assert "credit_is_balance" not in created
    assert _rows(conn) == [ON]
    assert "credit_is_balance" not in _names(conn)


def test_a_false_credit_stays_off_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert created["credit_is_balance"] is False
    assert _rows(conn) == [ON]
    assert "credit_is_balance" not in _names(conn)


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
        "new_item_id",
        "definition_id",
        "owner_subject_id",
        "definition_type",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "new_item_id",
        "definition_id",
        "owner_subject_id",
        "definition_type",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "new_item_id",
        "definition_id",
        "owner_subject_id",
        "definition_type",
        "kind",
        "event",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_missing_count_on_the_return_is_history_rewrite() -> None:
    for field in ("quantity", "left", "right"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_count_whose_type_is_not_int_is_history_rewrite() -> None:
    for field in ("quantity", "left", "right"):
        for planted in (True, False, 1.0, "2", None):
            conn = _private()

            def named(
                result: dict[str, object],
                chosen: str = field,
                value: object = planted,
            ) -> None:
                result[chosen] = value

            _mutate(conn, named)
            assert _tables(conn) == []


def test_a_bad_event_is_history_rewrite() -> None:
    for event in ("", "item.quantity_merged", "item.returned_to_owner"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = event) -> None:
            result["event"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "quantity_merge"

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


def test_a_credit_that_is_not_false_is_history_rewrite() -> None:
    for value in (True, 0, None, "false"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["credit_is_balance"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_planted_fungible_bit_is_history_rewrite() -> None:
    for value in (True, False, 1, "yes"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["is_fungible"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_null_fungible_bit_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["is_fungible"] = None

    created = _with(conn, named)
    assert created["is_fungible"] is None
    assert _rows(conn) == [ON]
    assert "is_fungible" not in _names(conn)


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
        INSERT INTO live_stack_split ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_for_the_same_eight_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[9] = "item.other"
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
    assert "stored" not in again
    assert again["event"] == "item.quantity_split"
    assert again["left"] + again["right"] == again["quantity"]
    assert again["owner_subject_id"] == "owner-1"
    assert again["credit_is_balance"] is False
    assert "is_fungible" not in again
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stack_split SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stack_split")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
