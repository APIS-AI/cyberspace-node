"""An item create is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_instance as item  # noqa: E402
import sprawl_live_item_create as live  # noqa: E402


class _Text(str):
    pass


ON = (
    "item_created",
    "item-1",
    "def-1",
    "owner-1",
    "owner-1",
    "evt-1",
    0,
    1,
    "material",
    "avatar_inventory",
    "owner-1",
    "item.created",
    "active",
    1,
    1,
    1,
    0,
    1,
    1,
)

_COLUMNS = """
    kind, item_id, definition_id, owner_subject_id, possessor_subject_id,
    created_by_event_id, is_fungible, quantity, definition_type,
    location_type, location_ref, event, lifecycle, one_owner,
    one_possession, record_kept, credit_is_balance, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "definition_id": "def-1",
        "owner_subject_id": "owner-1",
        "possessor_subject_id": "owner-1",
        "created_by_event_id": "evt-1",
        "is_fungible": False,
        "quantity": 1,
        "definition_exists": True,
        "definition_may_mint": True,
        "definition_type": "material",
        "location_type": "avatar_inventory",
        "location_ref": "owner-1",
    }
    fields.update(overrides)
    return live.store_item_create(conn, **fields)


def _order(rows: list[tuple[object, ...]]) -> list[tuple[object, ...]]:
    return sorted(
        rows,
        key=lambda row: tuple(
            (part is not None, "" if part is None else part) for part in row
        ),
    )


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_item_created'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_item_created
            """
        )
    ]
    return _order(found_rows)


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_item_create

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_create = wrapped
    try:
        with pytest.raises(item.ItemInstanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_item_create = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_item_create

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_create = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_item_create = original


def test_a_new_instance_starts_active() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "item_created"
    assert created["event"] == "item.created"
    assert created["item_id"] == "item-1"
    assert created["definition_id"] == "def-1"
    assert created["owner_subject_id"] == "owner-1"
    assert created["possessor_subject_id"] == "owner-1"
    assert created["created_by_event_id"] == "evt-1"
    assert created["is_fungible"] is False
    assert created["quantity"] == 1
    assert created["definition_type"] == "material"
    assert created["location_type"] == "avatar_inventory"
    assert created["location_ref"] == "owner-1"
    assert created["lifecycle"] == "active"
    assert created["one_owner"] is True
    assert created["one_possession"] is True
    assert created["destroyed_at"] is None
    assert created["record_kept"] is True
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["credit_is_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "definition_exists" not in created
    assert "definition_may_mint" not in created
    assert _rows(conn) == [ON]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_created)")
    ]
    assert names == [
        "kind",
        "item_id",
        "definition_id",
        "owner_subject_id",
        "possessor_subject_id",
        "created_by_event_id",
        "is_fungible",
        "quantity",
        "definition_type",
        "location_type",
        "location_ref",
        "event",
        "lifecycle",
        "one_owner",
        "one_possession",
        "record_kept",
        "credit_is_balance",
        "accepted",
        "readable",
    ]
    assert "destroyed_at" not in names
    assert "definition_exists" not in names
    assert "definition_may_mint" not in names
    assert "joins" not in names
    assert "holds_sol" not in names
    assert "writes_balance" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_item_created"]


def test_other_keys_are_rows() -> None:
    conn = _private()
    _save(conn)
    handed = _save(conn, possessor_subject_id="actor-2", location_ref="booth-3")
    assert handed["owner_subject_id"] == "owner-1"
    assert handed["possessor_subject_id"] == "actor-2"
    assert handed["one_owner"] is True
    assert handed["one_possession"] is True
    stack = _save(conn, is_fungible=True, quantity=8)
    assert stack["is_fungible"] is True
    assert stack["quantity"] == 8
    assert stack["credit_is_balance"] is False
    token = _save(
        conn,
        is_fungible=True,
        quantity=1,
        definition_type="service_token",
    )
    assert token["definition_type"] == "service_token"
    assert token["credit_is_balance"] is False
    assert token["writes_balance"] is False
    blank = _save(conn, definition_type=None)
    assert blank["definition_type"] is None
    assert blank["credit_is_balance"] is False
    empty = _save(conn, definition_type="")
    assert empty["definition_type"] == ""
    spaced_type = _save(conn, definition_type=" ")
    assert spaced_type["definition_type"] == " "
    spaced = _save(conn, item_id=" ")
    assert spaced["item_id"] == " "
    defined = _save(conn, definition_id=" ")
    assert defined["definition_id"] == " "
    owner = _save(conn, owner_subject_id=" ")
    assert owner["owner_subject_id"] == " "
    possessor = _save(conn, possessor_subject_id=" ")
    assert possessor["possessor_subject_id"] == " "
    created_by = _save(conn, created_by_event_id=" ")
    assert created_by["created_by_event_id"] == " "
    place_type = _save(conn, location_type=" ")
    assert place_type["location_type"] == " "
    place = _save(conn, location_ref=" ")
    assert place["location_ref"] == " "
    other = _save(conn, definition_id="def-other")
    assert other["definition_id"] == "def-other"
    assert len(_rows(conn)) == 15
    assert ON in _rows(conn)
    assert "item-secret" not in repr(_rows(conn))


def test_a_null_definition_type_does_not_match_a_named_one() -> None:
    conn = _private()
    _save(conn, definition_type=None)
    _save(conn, definition_type="material")
    _save(conn, definition_type="")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, definition_type=None)
    assert again["definition_type"] is None
    assert again["credit_is_balance"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert len(_rows(conn)) == 3


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"definition_id": ""}, "id_missing"),
        ({"owner_subject_id": None}, "id_missing"),
        ({"possessor_subject_id": ""}, "id_missing"),
        ({"created_by_event_id": None}, "id_missing"),
        ({"definition_exists": False}, "definition_missing"),
        ({"definition_exists": None}, "definition_missing"),
        (
            {"definition_exists": False, "definition_may_mint": False},
            "definition_missing",
        ),
        ({"definition_may_mint": False}, "mint_closed"),
        ({"definition_may_mint": None}, "mint_closed"),
        ({"is_fungible": None}, "bad_fungible"),
        ({"is_fungible": 1}, "bad_fungible"),
        ({"is_fungible": "item-secret"}, "bad_fungible"),
        ({"quantity": 0}, "quantity_fixed"),
        ({"quantity": 2}, "quantity_fixed"),
        ({"quantity": True}, "quantity_fixed"),
        ({"quantity": 1.0}, "quantity_fixed"),
        ({"is_fungible": True, "quantity": 0}, "quantity_low"),
        ({"is_fungible": True, "quantity": -3}, "quantity_low"),
        ({"is_fungible": True, "quantity": True}, "quantity_low"),
        ({"is_fungible": True, "quantity": 1.5}, "quantity_low"),
        ({"location_type": ""}, "bad_location"),
        ({"location_type": None}, "bad_location"),
        ({"location_ref": ""}, "bad_location"),
        ({"location_ref": None}, "bad_location"),
        ({"location_type": "room", "location_ref": ""}, "bad_location"),
    )
    for overrides, code in refusals:
        with pytest.raises(item.ItemInstanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "item-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(item.ItemInstanceError) as caught:
        live.store_item_create(
            None,
            item_id="item-1",
            definition_id="def-1",
            owner_subject_id="owner-1",
            possessor_subject_id="owner-1",
            created_by_event_id="evt-1",
            is_fungible=False,
            quantity=1,
            definition_exists=True,
            definition_may_mint=True,
            definition_type="material",
            location_type="avatar_inventory",
            location_ref="owner-1",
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
        result.pop("readable", None)

    _with(conn, drop)
    assert _rows(conn) == [ON]


def test_a_missing_event_still_records_as_item_created() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["event"]

    created = _with(conn, drop)
    assert "event" not in created
    assert _rows(conn) == [ON]


def test_a_missing_lifecycle_still_records_as_active() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["lifecycle"]

    created = _with(conn, drop)
    assert "lifecycle" not in created
    assert _rows(conn) == [ON]


def test_a_missing_true_bit_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["one_owner"]
        del result["one_possession"]
        del result["record_kept"]

    created = _with(conn, drop)
    assert "one_owner" not in created
    assert "record_kept" not in created
    assert _rows(conn) == [ON]


def test_a_missing_credit_bit_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["credit_is_balance"]

    created = _with(conn, drop, definition_type="service_token")
    assert "credit_is_balance" not in created
    expected = list(ON)
    expected[8] = "service_token"
    assert _rows(conn) == [tuple(expected)]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("joins", None)

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [ON]
    assert "joins" not in repr(_rows(conn))


def test_a_missing_destroyed_at_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["destroyed_at"]

    created = _with(conn, drop)
    assert "destroyed_at" not in created
    assert _rows(conn) == [ON]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_created)")
    ]
    assert "destroyed_at" not in names


def test_a_null_destroyed_at_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["destroyed_at"] = None

    created = _with(conn, named)
    assert created["destroyed_at"] is None
    assert _rows(conn) == [ON]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_created)")
    ]
    assert "destroyed_at" not in names


def test_a_planted_destroyed_at_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["destroyed_at"] = "item-secret"

    _mutate(conn, named)
    assert _tables(conn) == []
    assert "item-secret" not in repr(_rows(conn))


def test_a_null_definition_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["definition_exists"] = None
        result["definition_may_mint"] = None

    created = _with(conn, named)
    assert created["definition_exists"] is None
    assert created["definition_may_mint"] is None
    assert _rows(conn) == [ON]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_created)")
    ]
    assert "definition_exists" not in names
    assert "definition_may_mint" not in names


def test_a_planted_definition_flag_is_history_rewrite() -> None:
    conn = _private()

    def exists(result: dict[str, object]) -> None:
        result["definition_exists"] = True

    _mutate(conn, exists)

    def mint(result: dict[str, object]) -> None:
        result["definition_may_mint"] = "item-secret"

    _mutate(conn, mint)
    assert _tables(conn) == []
    assert "item-secret" not in repr(_rows(conn))


def test_a_missing_id_on_the_return_is_history_rewrite() -> None:
    conn = _private()
    for field in (
        "item_id",
        "definition_id",
        "owner_subject_id",
        "possessor_subject_id",
        "created_by_event_id",
        "location_type",
        "location_ref",
    ):

        def drop(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, drop)

        def empty(result: dict[str, object], name: str = field) -> None:
            result[name] = ""

        _mutate(conn, empty)

        def subclass(result: dict[str, object], name: str = field) -> None:
            result[name] = _Text("item-1")

        _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_fungible_bit_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["is_fungible"]

    _mutate(conn, drop)

    def counted(result: dict[str, object]) -> None:
        result["is_fungible"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_bad_quantity_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["quantity"]

    _mutate(conn, drop)

    def flagged(result: dict[str, object]) -> None:
        result["quantity"] = True

    _mutate(conn, flagged)

    def widened(result: dict[str, object]) -> None:
        result["quantity"] = 2

    _mutate(conn, widened)

    def low(result: dict[str, object]) -> None:
        result["quantity"] = 0

    _mutate(conn, low, is_fungible=True, quantity=4)
    assert _tables(conn) == []


def test_a_bad_definition_type_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["definition_type"]

    _mutate(conn, drop)

    def counted(result: dict[str, object]) -> None:
        result["definition_type"] = 1

    _mutate(conn, counted)

    def subclass(result: dict[str, object]) -> None:
        result["definition_type"] = _Text("service_token")

    _mutate(conn, subclass)
    assert _tables(conn) == []
    assert "service_token" not in repr(_rows(conn))


def test_a_service_token_does_not_make_a_credit() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["credit_is_balance"] = True

    _mutate(conn, named, definition_type="service_token")
    assert _tables(conn) == []


def test_a_fixed_field_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def event(result: dict[str, object]) -> None:
        result["event"] = "item.minted"

    _mutate(conn, event)

    def event_type(result: dict[str, object]) -> None:
        result["event"] = _Text("item.created")

    _mutate(conn, event_type)

    def life(result: dict[str, object]) -> None:
        result["lifecycle"] = "suspended"

    _mutate(conn, life)

    def life_type(result: dict[str, object]) -> None:
        result["lifecycle"] = _Text("active")

    _mutate(conn, life_type)

    def owner(result: dict[str, object]) -> None:
        result["one_owner"] = False

    _mutate(conn, owner)

    def possession(result: dict[str, object]) -> None:
        result["one_possession"] = 1

    _mutate(conn, possession)

    def kept(result: dict[str, object]) -> None:
        result["record_kept"] = False

    _mutate(conn, kept)

    def credit(result: dict[str, object]) -> None:
        result["credit_is_balance"] = 0

    _mutate(conn, credit)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "item_lifecycle"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("item_created")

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

    def balance(result: dict[str, object]) -> None:
        result["writes_balance"] = True

    _mutate(conn, balance)
    assert _tables(conn) == []


def test_a_false_joins_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = False

    created = _with(conn, named)
    assert created["joins"] is False
    assert _rows(conn) == [ON]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_created)")
    ]
    assert "joins" not in names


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


def test_a_false_stored_bit_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = False

    created = _with(conn, named)
    assert created["stored"] is False
    assert _rows(conn) == [ON]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_created)")
    ]
    assert "stored" not in names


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
        INSERT INTO live_item_created ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_field_for_the_same_ten_is_history_rewrite() -> None:
    for index, planted_bit in (
        (11, "item.minted"),
        (12, "suspended"),
        (13, 0),
        (14, 0),
        (15, 0),
        (16, 1),
    ):
        conn = _private()
        planted = list(ON)
        planted[index] = planted_bit
        before = _plant(conn, planted)
        _mutate(conn, lambda result: None)
        assert "\n".join(conn.iterdump()) == before
        assert _rows(conn) == [tuple(planted)]


def test_the_same_ten_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["credit_is_balance"] is False
    assert again["lifecycle"] == "active"
    assert again["event"] == "item.created"
    assert "stored" not in again
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_item_created SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_item_created")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
