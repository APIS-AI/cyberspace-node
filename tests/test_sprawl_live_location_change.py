"""A location change is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_location as location  # noqa: E402
import sprawl_live_location_change as live  # noqa: E402


class _Text(str):
    pass


_TYPES = (
    "avatar_inventory",
    "room_environment",
    "container",
    "vault",
    "booth",
    "in_transit",
    "bridge_escrow",
    "unknown",
    "lost",
)


def _row(
    location_type: str = "container",
    *,
    item_id: str = "item-1",
    owner_subject_id: str = "owner-1",
    location_ref: str = "bag-1",
    lifecycle: str = "active",
    actor_is_owner: int = 1,
) -> tuple[object, ...]:
    return (
        "location_change",
        item_id,
        owner_subject_id,
        location_type,
        location_ref,
        lifecycle,
        actor_is_owner,
        "item.possession_changed",
        0,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, owner_subject_id, location_type, location_ref, lifecycle,
    actor_is_owner, event, owner_changed, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "owner_subject_id": "owner-1",
        "to_location_type": "container",
        "location_ref": "bag-1",
        "owner_changed": False,
        "lifecycle": "active",
        "actor_is_owner": True,
    }
    fields.update(overrides)
    return live.store_location_change(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_location_change'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_location_change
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
    original = live.check_location_change

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_location_change = wrapped
    try:
        with pytest.raises(location.ItemLocationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_location_change = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_location_change

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_location_change = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_location_change = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_location_change)")
    ]


def test_a_location_change_keeps_the_owner() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "location_change"
    assert created["event"] == "item.possession_changed"
    assert created["item_id"] == "item-1"
    assert created["owner_subject_id"] == "owner-1"
    assert created["location_type"] == "container"
    assert created["location_ref"] == "bag-1"
    assert created["lifecycle"] == "active"
    assert created["actor_is_owner"] is True
    assert created["owner_changed"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "item_id",
        "owner_subject_id",
        "location_type",
        "location_ref",
        "lifecycle",
        "actor_is_owner",
        "event",
        "owner_changed",
        "accepted",
        "readable",
    ]
    assert "joins" not in _names(conn)
    assert "holds_sol" not in _names(conn)
    assert "writes_balance" not in _names(conn)
    assert "balance" not in _names(conn)
    assert "fee" not in _names(conn)
    assert _tables(conn) == ["live_location_change"]


def test_each_location_type_is_a_row() -> None:
    conn = _private()
    for place in _TYPES:
        moved = _save(conn, to_location_type=place, location_ref="place-1")
        assert moved["location_type"] == place
        assert moved["owner_subject_id"] == "owner-1"
        assert moved["event"] == "item.possession_changed"
    assert _rows(conn) == sorted(
        _row(place, location_ref="place-1") for place in _TYPES
    )


def test_an_empty_unknown_ref_is_its_own_row() -> None:
    conn = _private()
    blank = _save(conn, to_location_type="unknown", location_ref="")
    assert blank["location_type"] == "unknown"
    assert blank["location_ref"] == ""
    assert blank["owner_changed"] is False
    noted = _save(conn, to_location_type="unknown", location_ref=" ")
    assert noted["location_ref"] == " "
    assert _rows(conn) == [
        _row("unknown", location_ref=""),
        _row("unknown", location_ref=" "),
    ]


def test_a_suspended_owner_records_the_actor_bit() -> None:
    conn = _private()
    moved = _save(
        conn,
        lifecycle="suspended",
        actor_is_owner=True,
        to_location_type="vault",
        location_ref="vault-1",
    )
    assert moved["lifecycle"] == "suspended"
    assert moved["actor_is_owner"] is True
    assert moved["owner_subject_id"] == "owner-1"
    assert _rows(conn) == [
        _row("vault", location_ref="vault-1", lifecycle="suspended")
    ]


def test_an_active_lifecycle_records_either_actor_bit() -> None:
    conn = _private()
    owned = _save(conn, actor_is_owner=True)
    other = _save(conn, actor_is_owner=False)
    assert owned["actor_is_owner"] is True
    assert other["actor_is_owner"] is False
    assert _rows(conn) == [_row(actor_is_owner=0), _row(actor_is_owner=1)]


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id=" ")
    _save(conn, owner_subject_id=" ")
    _save(conn, to_location_type="lost", location_ref="where")
    _save(conn, location_ref=" ")
    _save(conn, lifecycle="")
    _save(conn, lifecycle=" ")
    _save(conn, actor_is_owner=False)
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id=" "),
            _row(owner_subject_id=" "),
            _row("lost", location_ref="where"),
            _row(location_ref=" "),
            _row(lifecycle=""),
            _row(lifecycle=" "),
            _row(actor_is_owner=0),
        ]
    )


def test_a_lifecycle_the_check_refuses_still_records() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["lifecycle"] = "wrapped_external"

    created = _with(conn, named)
    assert created["lifecycle"] == "wrapped_external"
    assert created["event"] == "item.possession_changed"
    assert created["owner_changed"] is False
    assert _rows(conn) == [_row(lifecycle="wrapped_external")]


def test_an_empty_ref_on_the_return_still_records() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["location_ref"] = ""

    created = _with(conn, named)
    assert created["location_ref"] == ""
    assert created["location_type"] == "container"
    assert _rows(conn) == [_row(location_ref="")]


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"owner_subject_id": ""}, "id_missing"),
        ({"owner_subject_id": None}, "id_missing"),
        ({"owner_subject_id": _Text("owner-1")}, "id_missing"),
        ({"to_location_type": ""}, "bad_location"),
        ({"to_location_type": "room"}, "bad_location"),
        ({"to_location_type": None}, "bad_location"),
        ({"to_location_type": _Text("container")}, "bad_location"),
        ({"to_location_type": "location-secret"}, "bad_location"),
        ({"to_location_type": "lost", "location_ref": ""}, "ref_missing"),
        ({"location_ref": None}, "ref_missing"),
        ({"location_ref": _Text("bag-1")}, "ref_missing"),
        (
            {"to_location_type": "unknown", "location_ref": None},
            "ref_missing",
        ),
        ({"owner_changed": True}, "ownership_changed"),
        ({"owner_changed": None}, "ownership_changed"),
        ({"owner_changed": 0}, "ownership_changed"),
        ({"lifecycle": "wrapped_external"}, "wrapped"),
        ({"lifecycle": "quarantined", "actor_is_owner": True}, "quarantined"),
        (
            {"lifecycle": "suspended", "actor_is_owner": False},
            "suspended",
        ),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(location.ItemLocationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "location-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(location.ItemLocationError) as caught:
        live.store_location_change(
            None,
            item_id="item-1",
            owner_subject_id="owner-1",
            to_location_type="container",
            location_ref="bag-1",
            owner_changed=False,
            lifecycle="active",
            actor_is_owner=True,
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


def test_a_missing_owner_changed_still_records_as_false() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["owner_changed"]

    created = _with(conn, named)
    assert "owner_changed" not in created
    assert _rows(conn) == [ON]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "joins" not in created
    assert _rows(conn) == [ON]
    assert "joins" not in _names(conn)


def test_a_missing_id_on_the_return_is_history_rewrite() -> None:
    for field in ("item_id", "owner_subject_id"):
        conn = _private()

        def named(result: dict[str, object], dropped: str = field) -> None:
            del result[dropped]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in ("item_id", "owner_subject_id"):
        conn = _private()

        def named(result: dict[str, object], dropped: str = field) -> None:
            result[dropped] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field, value in (
        ("item_id", _Text("item-1")),
        ("owner_subject_id", _Text("owner-1")),
        ("location_type", _Text("container")),
        ("location_ref", _Text("bag-1")),
        ("lifecycle", _Text("active")),
        ("event", _Text("item.possession_changed")),
        ("kind", _Text("location_change")),
    ):
        conn = _private()

        def named(
            result: dict[str, object],
            dropped: str = field,
            planted: object = value,
        ) -> None:
            result[dropped] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_bad_location_on_the_return_is_history_rewrite() -> None:
    for planted in ("", "room", None):
        conn = _private()

        def named(
            result: dict[str, object],
            value: object = planted,
        ) -> None:
            result["location_type"] = value

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_missing_location_field_is_history_rewrite() -> None:
    for field in (
        "location_type",
        "location_ref",
        "lifecycle",
        "actor_is_owner",
    ):
        conn = _private()

        def named(result: dict[str, object], dropped: str = field) -> None:
            del result[dropped]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_ref_whose_type_is_not_str_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["location_ref"] = None

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_lifecycle_whose_type_is_not_str_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["lifecycle"] = None

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_actor_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["actor_is_owner"] = 1

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_wrong_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = "item.moved"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_true_owner_changed_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["owner_changed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_owner_changed_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["owner_changed"] = 0

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "location"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    for planted in (True, None, 0):
        conn = _private()

        def named(
            result: dict[str, object],
            value: object = planted,
        ) -> None:
            result["joins"] = value

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_true_balance_flag_is_history_rewrite() -> None:
    for field in ("holds_sol", "writes_balance"):
        conn = _private()

        def named(result: dict[str, object], dropped: str = field) -> None:
            result[dropped] = True

        _mutate(conn, named)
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
        INSERT INTO live_location_change ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_or_owner_changed_is_history_rewrite() -> None:
    for index, planted_bit in ((7, "item.moved"), (8, 1)):
        conn = _private()
        planted = list(ON)
        planted[index] = planted_bit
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
    assert "stored" not in again
    assert again["event"] == "item.possession_changed"
    assert again["owner_changed"] is False
    assert again["owner_subject_id"] == "owner-1"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_location_change SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_location_change")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
