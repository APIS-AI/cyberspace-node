"""A stack merge is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_stack as stack  # noqa: E402
import sprawl_live_stack_merge as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    kept_item_id: str = "item-1",
    consumed_item_id: str = "item-2",
    definition_id: str = "def-token",
    owner_subject_id: str = "owner-1",
    location_type: str = "inventory",
    location_ref: str = "inv-owner-1",
    quantity: int = 5,
    event: str = "item.quantity_merged",
) -> tuple[object, ...]:
    return (
        "quantity_merge",
        kept_item_id,
        consumed_item_id,
        definition_id,
        owner_subject_id,
        location_type,
        location_ref,
        quantity,
        event,
        1,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, kept_item_id, consumed_item_id, definition_id, owner_subject_id,
    location_type, location_ref, quantity, event, consumed_kept, accepted,
    readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "kept_item_id": "item-1",
        "consumed_item_id": "item-2",
        "definition_id": "def-token",
        "other_definition_id": "def-token",
        "owner_subject_id": "owner-1",
        "other_owner_subject_id": "owner-1",
        "location_type": "inventory",
        "location_ref": "inv-owner-1",
        "other_location_type": "inventory",
        "other_location_ref": "inv-owner-1",
        "is_fungible": True,
        "other_is_fungible": True,
        "quantity": 2,
        "other_quantity": 3,
    }
    fields.update(overrides)
    return live.store_stack_merge(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stack_merge'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stack_merge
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
    original = live.check_stack_merge

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stack_merge = wrapped
    try:
        with pytest.raises(stack.ItemStackError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stack_merge = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stack_merge

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stack_merge = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stack_merge = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_stack_merge)")
    ]


def test_a_merge_keeps_the_owner_the_definition_and_the_location() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "quantity_merge"
    assert created["event"] == "item.quantity_merged"
    assert created["kept_item_id"] == "item-1"
    assert created["consumed_item_id"] == "item-2"
    assert created["definition_id"] == "def-token"
    assert created["owner_subject_id"] == "owner-1"
    assert created["location_type"] == "inventory"
    assert created["location_ref"] == "inv-owner-1"
    assert created["quantity"] == 5
    assert created["consumed_kept"] is True
    assert created["credit_is_balance"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "is_fungible" not in created
    assert "other_quantity" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "kept_item_id",
        "consumed_item_id",
        "definition_id",
        "owner_subject_id",
        "location_type",
        "location_ref",
        "quantity",
        "event",
        "consumed_kept",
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
        "other_definition_id",
        "other_owner_subject_id",
        "other_location_type",
        "other_location_ref",
        "other_is_fungible",
        "other_quantity",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_stack_merge"]
    source = inspect.getsource(live)
    assert "store_stack_split(" not in source
    assert "import sprawl_live_stack_split" not in source
    assert "check_stack_split(" not in source
    assert "check_item_suspend(" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, kept_item_id="item-3")
    _save(conn, consumed_item_id="item-9")
    _save(
        conn,
        definition_id="def-2",
        other_definition_id="def-2",
    )
    _save(
        conn,
        owner_subject_id="owner-2",
        other_owner_subject_id="owner-2",
    )
    _save(
        conn,
        location_type="room",
        other_location_type="room",
    )
    _save(
        conn,
        location_ref="inv-2",
        other_location_ref="inv-2",
    )
    _save(conn, quantity=1, other_quantity=1)
    assert _rows(conn) == sorted(
        [
            ON,
            _row(kept_item_id="item-3"),
            _row(consumed_item_id="item-9"),
            _row(definition_id="def-2"),
            _row(owner_subject_id="owner-2"),
            _row(location_type="room"),
            _row(location_ref="inv-2"),
            _row(quantity=2),
        ]
    )


def test_a_whitespace_id_is_its_own_row() -> None:
    conn = _private()
    _save(conn, kept_item_id=" ")
    _save(conn, consumed_item_id=" ")
    _save(conn, definition_id=" ", other_definition_id=" ")
    _save(conn, owner_subject_id=" ", other_owner_subject_id=" ")
    _save(conn, location_type=" ", other_location_type=" ")
    _save(conn, location_ref=" ", other_location_ref=" ")
    assert _rows(conn) == sorted(
        [
            _row(kept_item_id=" "),
            _row(consumed_item_id=" "),
            _row(definition_id=" "),
            _row(owner_subject_id=" "),
            _row(location_type=" "),
            _row(location_ref=" "),
        ]
    )


def test_the_same_item_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["consumed_item_id"] = result["kept_item_id"]

    created = _with(conn, named)
    assert created["kept_item_id"] == "item-1"
    assert created["consumed_item_id"] == "item-1"
    assert created["event"] == "item.quantity_merged"
    assert _rows(conn) == sorted([ON, _row(consumed_item_id="item-1")])


def test_a_quantity_that_is_not_the_sum_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["quantity"] = 9

    created = _with(conn, named)
    assert created["quantity"] == 9
    assert _rows(conn) == sorted([ON, _row(quantity=9)])


def test_a_quantity_below_one_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["quantity"] = 0

    created = _with(conn, named)
    assert created["quantity"] == 0
    assert _rows(conn) == sorted([ON, _row(quantity=0)])

    def lower(result: dict[str, object]) -> None:
        result["quantity"] = -1

    created = _with(conn, lower)
    assert created["quantity"] == -1
    assert _rows(conn) == sorted([ON, _row(quantity=0), _row(quantity=-1)])


def test_a_different_location_type_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["location_type"] = "vault"

    created = _with(conn, named)
    assert created["location_type"] == "vault"
    assert _rows(conn) == sorted([ON, _row(location_type="vault")])


def test_refusals_do_not_write() -> None:
    cases = (
        ({"kept_item_id": ""}, "id_missing"),
        ({"kept_item_id": None}, "id_missing"),
        ({"kept_item_id": _Text("item-1")}, "id_missing"),
        ({"kept_item_id": _Text("merge-secret")}, "id_missing"),
        ({"consumed_item_id": ""}, "id_missing"),
        ({"consumed_item_id": None}, "id_missing"),
        ({"consumed_item_id": _Text("item-2")}, "id_missing"),
        ({"definition_id": ""}, "id_missing"),
        ({"definition_id": None}, "id_missing"),
        ({"definition_id": _Text("def-token")}, "id_missing"),
        ({"other_definition_id": ""}, "id_missing"),
        ({"other_definition_id": _Text("def-token")}, "id_missing"),
        ({"owner_subject_id": ""}, "id_missing"),
        ({"owner_subject_id": None}, "id_missing"),
        ({"owner_subject_id": _Text("owner-1")}, "id_missing"),
        ({"other_owner_subject_id": ""}, "id_missing"),
        ({"location_type": ""}, "id_missing"),
        ({"location_type": None}, "id_missing"),
        ({"location_type": _Text("inventory")}, "id_missing"),
        ({"location_ref": ""}, "id_missing"),
        ({"location_ref": _Text("inv-owner-1")}, "id_missing"),
        ({"other_location_type": ""}, "id_missing"),
        ({"other_location_ref": ""}, "id_missing"),
        ({"consumed_item_id": "item-1"}, "same_item"),
        ({"is_fungible": False}, "not_fungible"),
        ({"is_fungible": None}, "not_fungible"),
        ({"is_fungible": 1}, "not_fungible"),
        ({"is_fungible": "yes"}, "not_fungible"),
        ({"other_is_fungible": False}, "not_fungible"),
        ({"other_is_fungible": None}, "not_fungible"),
        ({"other_is_fungible": 1}, "not_fungible"),
        ({"other_definition_id": "def-other"}, "definition_mismatch"),
        ({"other_owner_subject_id": "owner-2"}, "owner_mismatch"),
        ({"other_location_type": "room"}, "location_mismatch"),
        ({"other_location_ref": "inv-2"}, "location_mismatch"),
        ({"quantity": True}, "quantity_low"),
        ({"quantity": False}, "quantity_low"),
        ({"quantity": "2"}, "quantity_low"),
        ({"quantity": None}, "quantity_low"),
        ({"quantity": 0}, "quantity_low"),
        ({"quantity": -1}, "quantity_low"),
        ({"other_quantity": True}, "quantity_low"),
        ({"other_quantity": 0}, "quantity_low"),
        ({"other_quantity": None}, "quantity_low"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(stack.ItemStackError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "merge-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(stack.ItemStackError) as caught:
        live.store_stack_merge(
            None,
            kept_item_id="item-1",
            consumed_item_id="item-2",
            definition_id="def-token",
            other_definition_id="def-token",
            owner_subject_id="owner-1",
            other_owner_subject_id="owner-1",
            location_type="inventory",
            location_ref="inv-owner-1",
            other_location_type="inventory",
            other_location_ref="inv-owner-1",
            is_fungible=True,
            other_is_fungible=True,
            quantity=2,
            other_quantity=3,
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


def test_a_missing_consumed_kept_still_records_as_true() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["consumed_kept"]

    created = _with(conn, named)
    assert "consumed_kept" not in created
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
        "kept_item_id",
        "consumed_item_id",
        "definition_id",
        "owner_subject_id",
        "location_type",
        "location_ref",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in (
        "kept_item_id",
        "consumed_item_id",
        "definition_id",
        "owner_subject_id",
        "location_type",
        "location_ref",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in (
        "kept_item_id",
        "consumed_item_id",
        "definition_id",
        "owner_subject_id",
        "location_type",
        "location_ref",
        "kind",
        "event",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_location_whose_type_is_not_str_is_history_rewrite() -> None:
    for field in ("location_type", "location_ref"):
        for planted in (None, 1, True):
            conn = _private()

            def named(
                result: dict[str, object],
                chosen: str = field,
                value: object = planted,
            ) -> None:
                result[chosen] = value

            _mutate(conn, named)
            assert _tables(conn) == []


def test_a_missing_quantity_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["quantity"]

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_quantity_whose_type_is_not_int_is_history_rewrite() -> None:
    for planted in (True, False, 1.0, "5", None):
        conn = _private()

        def named(result: dict[str, object], value: object = planted) -> None:
            result["quantity"] = value

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_bad_event_is_history_rewrite() -> None:
    for event in ("", "item.quantity_split", "item.returned_to_owner"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = event) -> None:
            result["event"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_consumed_kept_that_is_not_true_is_history_rewrite() -> None:
    for planted in (False, 0, 1, None, "true"):
        conn = _private()

        def named(result: dict[str, object], value: object = planted) -> None:
            result["consumed_kept"] = value

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "quantity_split"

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


def test_a_planted_field_is_history_rewrite() -> None:
    planted = {
        "other_definition_id": "def-token",
        "other_owner_subject_id": "owner-1",
        "other_location_type": "inventory",
        "other_location_ref": "inv-owner-1",
        "is_fungible": True,
        "other_is_fungible": False,
        "other_quantity": 3,
    }
    for name, value in planted.items():
        conn = _private()

        def named(
            result: dict[str, object],
            chosen: str = name,
            planted_value: object = value,
        ) -> None:
            result[chosen] = planted_value

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_null_planted_field_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["other_definition_id"] = None
        result["other_owner_subject_id"] = None
        result["other_location_type"] = None
        result["other_location_ref"] = None
        result["is_fungible"] = None
        result["other_is_fungible"] = None
        result["other_quantity"] = None

    created = _with(conn, named)
    assert created["is_fungible"] is None
    assert created["other_quantity"] is None
    assert _rows(conn) == [ON]
    assert "is_fungible" not in _names(conn)
    assert "other_quantity" not in _names(conn)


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
        INSERT INTO live_stack_merge ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_for_the_same_seven_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[8] = "item.other"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_consumed_kept_for_the_same_seven_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[9] = 0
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
    assert "stored" not in again
    assert again["event"] == "item.quantity_merged"
    assert again["quantity"] == 5
    assert again["consumed_kept"] is True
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
        conn.execute("UPDATE live_stack_merge SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stack_merge")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
