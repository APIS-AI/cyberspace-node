"""A node spawn is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_location as location  # noqa: E402
import sprawl_live_node_spawn as live  # noqa: E402


class _Text(str):
    pass


_TARGETS = ("room_environment", "booth")


def _row(
    location_type: str = "room_environment",
    *,
    item_id: str = "item-1",
    owner_subject_id: str = "owner-1",
    actor_subject_id: str = "owner-1",
    location_ref: str = "room-9",
    lifecycle: str = "active",
    actor_is_owner: int = 1,
    has_permission: int = 0,
) -> tuple[object, ...]:
    return (
        "node_spawn",
        item_id,
        owner_subject_id,
        actor_subject_id,
        location_type,
        location_ref,
        lifecycle,
        actor_is_owner,
        has_permission,
        "item.spawned_in_node",
        0,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, owner_subject_id, actor_subject_id, location_type,
    location_ref, lifecycle, actor_is_owner, has_permission, event,
    owner_changed, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "owner_subject_id": "owner-1",
        "actor_subject_id": "owner-1",
        "to_location_type": "room_environment",
        "location_ref": "room-9",
        "actor_is_owner": True,
        "has_permission": False,
        "lifecycle": "active",
    }
    fields.update(overrides)
    return live.store_node_spawn(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_node_spawn'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_node_spawn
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
    original = live.check_node_spawn

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_node_spawn = wrapped
    try:
        with pytest.raises(location.ItemLocationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_node_spawn = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_node_spawn

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_node_spawn = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_node_spawn = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_node_spawn)")
    ]


def test_a_spawn_keeps_the_owner() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "node_spawn"
    assert created["event"] == "item.spawned_in_node"
    assert created["item_id"] == "item-1"
    assert created["owner_subject_id"] == "owner-1"
    assert created["actor_subject_id"] == "owner-1"
    assert created["location_type"] == "room_environment"
    assert created["location_ref"] == "room-9"
    assert created["lifecycle"] == "active"
    assert created["actor_is_owner"] is True
    assert created["has_permission"] is False
    assert created["owner_changed"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "currently_possessing" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "item_id",
        "owner_subject_id",
        "actor_subject_id",
        "location_type",
        "location_ref",
        "lifecycle",
        "actor_is_owner",
        "has_permission",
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
    assert _tables(conn) == ["live_node_spawn"]
    params = inspect.signature(live.store_node_spawn).parameters
    assert "currently_possessing" not in params
    assert "possessor_subject_id" not in params
    assert "currently_possessing" not in inspect.signature(
        location.check_node_spawn
    ).parameters


def test_each_spawn_target_is_a_row() -> None:
    conn = _private()
    for place in _TARGETS:
        created = _save(
            conn,
            to_location_type=place,
            location_ref="place-1",
        )
        assert created["location_type"] == place
        assert created["owner_subject_id"] == "owner-1"
        assert created["has_permission"] is False
    assert _rows(conn) == sorted(
        _row(place, location_ref="place-1") for place in _TARGETS
    )


def test_a_permitted_actor_is_not_the_owner() -> None:
    conn = _private()
    _save(conn)
    created = _save(
        conn,
        actor_subject_id="actor-2",
        actor_is_owner=False,
        has_permission=True,
        to_location_type="booth",
        location_ref="booth-3",
    )
    assert created["owner_subject_id"] == "owner-1"
    assert created["actor_subject_id"] == "actor-2"
    assert created["actor_is_owner"] is False
    assert created["has_permission"] is True
    assert created["location_type"] == "booth"
    assert created["event"] == "item.spawned_in_node"
    assert created["owner_changed"] is False
    assert _rows(conn) == sorted(
        [
            ON,
            _row(
                "booth",
                actor_subject_id="actor-2",
                location_ref="booth-3",
                actor_is_owner=0,
                has_permission=1,
            ),
        ]
    )


def test_a_suspended_owner_records_the_actor_bit() -> None:
    conn = _private()
    created = _save(conn, lifecycle="suspended", actor_is_owner=True)
    assert created["lifecycle"] == "suspended"
    assert created["actor_is_owner"] is True
    assert created["has_permission"] is False
    assert created["owner_subject_id"] == "owner-1"
    assert _rows(conn) == [_row(lifecycle="suspended")]


def test_an_owner_permission_bit_is_another_row() -> None:
    conn = _private()
    _save(conn)
    created = _save(conn, has_permission=True)
    assert created["actor_is_owner"] is True
    assert created["has_permission"] is True
    assert _rows(conn) == [
        ON,
        _row(has_permission=1),
    ]


def test_a_whitespace_id_or_ref_is_its_own_row() -> None:
    conn = _private()
    _save(conn, item_id=" ")
    _save(conn, owner_subject_id=" ")
    _save(conn, actor_subject_id=" ")
    _save(conn, location_ref=" ")
    _save(conn, lifecycle="")
    _save(conn, lifecycle=" ")
    assert _rows(conn) == sorted(
        [
            _row(item_id=" "),
            _row(owner_subject_id=" "),
            _row(actor_subject_id=" "),
            _row(location_ref=" "),
            _row(lifecycle=""),
            _row(lifecycle=" "),
        ]
    )


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-2")
    _save(conn, owner_subject_id="owner-2")
    _save(conn, actor_subject_id="actor-2", has_permission=True, actor_is_owner=False)
    _save(conn, to_location_type="booth", location_ref="booth-3")
    _save(conn, location_ref="room-8")
    _save(conn, lifecycle="suspended")
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id="item-2"),
            _row(owner_subject_id="owner-2"),
            _row(
                actor_subject_id="actor-2",
                actor_is_owner=0,
                has_permission=1,
            ),
            _row("booth", location_ref="booth-3"),
            _row(location_ref="room-8"),
            _row(lifecycle="suspended"),
        ]
    )


def test_a_lifecycle_the_check_refuses_still_records() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["lifecycle"] = "wrapped_external"

    created = _with(conn, named)
    assert created["lifecycle"] == "wrapped_external"
    assert created["event"] == "item.spawned_in_node"
    assert _rows(conn) == [_row(lifecycle="wrapped_external")]


def test_a_spawn_denial_on_the_return_still_records() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_is_owner"] = False
        result["has_permission"] = False

    created = _with(conn, named)
    assert created["actor_is_owner"] is False
    assert created["has_permission"] is False
    assert created["owner_subject_id"] == "owner-1"
    assert _rows(conn) == sorted(
        [
            ON,
            _row(actor_is_owner=0, has_permission=0),
        ]
    )


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"owner_subject_id": ""}, "id_missing"),
        ({"actor_subject_id": ""}, "id_missing"),
        ({"to_location_type": "container"}, "not_spawn_target"),
        ({"to_location_type": "avatar_inventory"}, "not_spawn_target"),
        ({"to_location_type": ""}, "not_spawn_target"),
        ({"to_location_type": "spawn-secret"}, "not_spawn_target"),
        ({"to_location_type": _Text("booth")}, "not_spawn_target"),
        ({"location_ref": ""}, "ref_missing"),
        ({"location_ref": None}, "ref_missing"),
        ({"location_ref": _Text("room-9")}, "ref_missing"),
        (
            {"actor_is_owner": False, "has_permission": False},
            "spawn_denied",
        ),
        (
            {
                "actor_subject_id": "actor-2",
                "actor_is_owner": False,
                "has_permission": False,
            },
            "spawn_denied",
        ),
        ({"lifecycle": "wrapped_external"}, "wrapped"),
        ({"lifecycle": "quarantined"}, "quarantined"),
        (
            {
                "actor_subject_id": "actor-2",
                "actor_is_owner": False,
                "has_permission": True,
                "lifecycle": "suspended",
            },
            "suspended",
        ),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(location.ItemLocationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "spawn-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(location.ItemLocationError) as caught:
        live.store_node_spawn(
            None,
            item_id="item-1",
            owner_subject_id="owner-1",
            actor_subject_id="owner-1",
            to_location_type="room_environment",
            location_ref="room-9",
            actor_is_owner=True,
            has_permission=False,
            lifecycle="active",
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
    for field in ("item_id", "owner_subject_id", "actor_subject_id"):
        conn = _private()

        def named(result: dict[str, object], dropped: str = field) -> None:
            del result[dropped]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in ("item_id", "owner_subject_id", "actor_subject_id"):
        conn = _private()

        def named(result: dict[str, object], blank: str = field) -> None:
            result[blank] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "owner_subject_id",
        "actor_subject_id",
        "location_type",
        "location_ref",
        "lifecycle",
        "kind",
        "event",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_bad_location_on_the_return_is_history_rewrite() -> None:
    for place in ("", "container", "avatar_inventory", "room"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = place) -> None:
            result["location_type"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_missing_location_field_is_history_rewrite() -> None:
    for field in (
        "location_type",
        "location_ref",
        "lifecycle",
        "actor_is_owner",
        "has_permission",
    ):
        conn = _private()

        def named(result: dict[str, object], dropped: str = field) -> None:
            del result[dropped]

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


def test_a_lifecycle_whose_type_is_not_str_is_history_rewrite() -> None:
    conn = _private()
    with pytest.raises(location.ItemLocationError) as caught:
        _save(conn, lifecycle=1)
    assert caught.value.code == "history_rewrite"
    assert _tables(conn) == []
    with pytest.raises(location.ItemLocationError) as subclass:
        _save(conn, lifecycle=_Text("active"))
    assert subclass.value.code == "history_rewrite"
    assert _tables(conn) == []


def test_an_actor_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["actor_is_owner"] = 1

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_permission_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["has_permission"] = 1

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_wrong_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = "item.possession_changed"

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
        result["kind"] = "location_change"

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
        INSERT INTO live_node_spawn ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_or_owner_changed_is_history_rewrite() -> None:
    for index, planted_bit in ((9, "item.returned_to_owner"), (10, 1)):
        conn = _private()
        planted = list(ON)
        planted[index] = planted_bit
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
    assert again["event"] == "item.spawned_in_node"
    assert again["owner_changed"] is False
    assert again["has_permission"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_node_spawn SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_node_spawn")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
