"""A node return is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_location as location  # noqa: E402
import sprawl_live_node_return as live  # noqa: E402


class _Text(str):
    pass


_MODES = (
    ("return_one", "", "item.returned_to_owner"),
    ("return_all", "", "item.return_batch"),
    ("return_all_by_owner", "owner-1", "item.return_batch"),
)

_ROLES = ("owner", "node_operator", "return_permission")


def _row(
    mode: str = "return_one",
    *,
    item_id: str = "item-1",
    owner_subject_id: str = "owner-1",
    actor_role: str = "owner",
    location_ref: str = "owner-1",
    owner_filter: str = "",
    event: str | None = None,
) -> tuple[object, ...]:
    if event is None:
        event = (
            "item.returned_to_owner"
            if mode == "return_one"
            else "item.return_batch"
        )
    return (
        "node_return",
        item_id,
        owner_subject_id,
        mode,
        actor_role,
        location_ref,
        owner_filter,
        event,
        "avatar_inventory",
        0,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, owner_subject_id, mode, actor_role, location_ref,
    owner_filter, event, location_type, owner_changed, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "owner_subject_id": "owner-1",
        "mode": "return_one",
        "actor_role": "owner",
        "location_ref": "owner-1",
        "owner_filter": "",
    }
    fields.update(overrides)
    return live.store_node_return(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_node_return'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_node_return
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
    original = live.check_node_return

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_node_return = wrapped
    try:
        with pytest.raises(location.ItemLocationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_node_return = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_node_return

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_node_return = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_node_return = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_node_return)")
    ]


def test_a_return_keeps_the_owner() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "node_return"
    assert created["event"] == "item.returned_to_owner"
    assert created["item_id"] == "item-1"
    assert created["owner_subject_id"] == "owner-1"
    assert created["mode"] == "return_one"
    assert created["actor_role"] == "owner"
    assert created["location_type"] == "avatar_inventory"
    assert created["location_ref"] == "owner-1"
    assert created["owner_filter"] == ""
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
        "mode",
        "actor_role",
        "location_ref",
        "owner_filter",
        "event",
        "location_type",
        "owner_changed",
        "accepted",
        "readable",
    ]
    assert "joins" not in _names(conn)
    assert "holds_sol" not in _names(conn)
    assert "writes_balance" not in _names(conn)
    assert "balance" not in _names(conn)
    assert "fee" not in _names(conn)
    assert _tables(conn) == ["live_node_return"]
    source = inspect.getsource(live)
    assert "store_node_spawn(" not in source
    assert "import sprawl_live_node_spawn" not in source
    assert "sprawl_node_runtime" not in source


def test_each_mode_is_a_row() -> None:
    conn = _private()
    for mode, owner_filter, event in _MODES:
        created = _save(conn, mode=mode, owner_filter=owner_filter)
        assert created["mode"] == mode
        assert created["event"] == event
        assert created["owner_filter"] == owner_filter
        assert created["location_type"] == "avatar_inventory"
        assert created["owner_changed"] is False
        assert created["owner_subject_id"] == "owner-1"
    assert _rows(conn) == sorted(
        _row(mode, owner_filter=owner_filter, event=event)
        for mode, owner_filter, event in _MODES
    )


def test_each_role_is_a_row() -> None:
    conn = _private()
    for role in _ROLES:
        created = _save(conn, actor_role=role)
        assert created["actor_role"] == role
        assert created["event"] == "item.returned_to_owner"
        assert created["owner_subject_id"] == "owner-1"
    assert _rows(conn) == sorted(_row(actor_role=role) for role in _ROLES)


def test_a_non_empty_filter_on_return_one_is_its_own_row() -> None:
    conn = _private()
    _save(conn)
    created = _save(conn, owner_filter="owner-1")
    assert created["mode"] == "return_one"
    assert created["owner_filter"] == "owner-1"
    assert created["event"] == "item.returned_to_owner"
    assert _rows(conn) == sorted(
        [
            ON,
            _row(owner_filter="owner-1"),
        ]
    )


def test_a_filter_whose_type_is_not_str_becomes_empty() -> None:
    conn = _private()
    created = _save(conn, owner_filter=1)
    assert created["owner_filter"] == ""
    assert created["mode"] == "return_one"
    assert created["event"] == "item.returned_to_owner"
    batched = _save(conn, mode="return_all", owner_filter=None)
    assert batched["owner_filter"] == ""
    assert batched["event"] == "item.return_batch"
    subclass = _save(conn, owner_filter=_Text("kept"))
    assert subclass["owner_filter"] == ""
    assert _rows(conn) == sorted(
        [
            ON,
            _row("return_all"),
        ]
    )


def test_an_omitted_filter_records_as_empty() -> None:
    conn = _private()
    created = live.store_node_return(
        conn,
        item_id="item-1",
        owner_subject_id="owner-1",
        mode="return_one",
        actor_role="owner",
        location_ref="owner-1",
    )
    assert created["owner_filter"] == ""
    assert _rows(conn) == [ON]


def test_a_whitespace_id_or_filter_is_its_own_row() -> None:
    conn = _private()
    _save(conn, item_id=" ")
    _save(conn, owner_subject_id=" ", location_ref=" ")
    _save(conn, owner_filter=" ")
    assert _rows(conn) == sorted(
        [
            _row(item_id=" "),
            _row(owner_subject_id=" ", location_ref=" "),
            _row(owner_filter=" "),
        ]
    )


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-2")
    _save(conn, owner_subject_id="owner-2", location_ref="owner-2")
    _save(conn, mode="return_all")
    _save(conn, actor_role="node_operator")
    _save(conn, owner_filter="kept")
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id="item-2"),
            _row(owner_subject_id="owner-2", location_ref="owner-2"),
            _row("return_all"),
            _row(actor_role="node_operator"),
            _row(owner_filter="kept"),
        ]
    )


def test_a_ref_the_check_refuses_still_records() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["location_ref"] = " "

    created = _with(conn, named)
    assert created["location_ref"] == " "
    assert created["owner_subject_id"] == "owner-1"
    assert created["owner_changed"] is False
    assert _rows(conn) == sorted(
        [
            ON,
            _row(location_ref=" "),
        ]
    )


def test_an_empty_filter_the_check_refuses_still_records() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["mode"] = "return_all_by_owner"
        result["event"] = "item.return_batch"
        result["owner_filter"] = ""

    created = _with(conn, named)
    assert created["mode"] == "return_all_by_owner"
    assert created["owner_filter"] == ""
    assert created["event"] == "item.return_batch"
    assert _rows(conn) == [
        _row("return_all_by_owner", owner_filter="", event="item.return_batch")
    ]


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"owner_subject_id": ""}, "id_missing"),
        ({"owner_subject_id": _Text("owner-1")}, "id_missing"),
        ({"mode": "recall"}, "bad_mode"),
        ({"mode": ""}, "bad_mode"),
        ({"mode": "return-secret"}, "bad_mode"),
        ({"mode": _Text("return_one")}, "bad_mode"),
        ({"actor_role": "bystander"}, "return_denied"),
        ({"actor_role": ""}, "return_denied"),
        ({"actor_role": _Text("owner")}, "return_denied"),
        ({"location_ref": "room-9"}, "bad_target"),
        ({"location_ref": ""}, "bad_target"),
        ({"location_ref": None}, "bad_target"),
        ({"location_ref": _Text("owner-1")}, "bad_target"),
        (
            {"mode": "return_all_by_owner", "owner_filter": ""},
            "filter_missing",
        ),
        (
            {"mode": "return_all_by_owner", "owner_filter": None},
            "filter_missing",
        ),
        (
            {"mode": "return_all_by_owner", "owner_filter": 1},
            "filter_missing",
        ),
        (
            {
                "mode": "return_all_by_owner",
                "owner_filter": _Text("owner-1"),
            },
            "filter_missing",
        ),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(location.ItemLocationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "return-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(location.ItemLocationError) as caught:
        live.store_node_return(
            None,
            item_id="item-1",
            owner_subject_id="owner-1",
            mode="return_one",
            actor_role="owner",
            location_ref="owner-1",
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
    batched = _with(conn, named, mode="return_all")
    assert "event" not in batched
    assert _rows(conn) == sorted([ON, _row("return_all")])


def test_a_missing_location_type_still_records_as_avatar_inventory() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["location_type"]

    created = _with(conn, named)
    assert "location_type" not in created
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

        def named(result: dict[str, object], blank: str = field) -> None:
            result[blank] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "owner_subject_id",
        "mode",
        "actor_role",
        "location_ref",
        "owner_filter",
        "kind",
        "event",
        "location_type",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_bad_mode_on_the_return_is_history_rewrite() -> None:
    for mode in ("", "recall", "return"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = mode) -> None:
            result["mode"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_bad_role_on_the_return_is_history_rewrite() -> None:
    for role in ("", "bystander", "owner "):
        conn = _private()

        def named(result: dict[str, object], chosen: str = role) -> None:
            result["actor_role"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_missing_choice_or_ref_is_history_rewrite() -> None:
    for field in ("mode", "actor_role", "location_ref", "owner_filter"):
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


def test_a_filter_whose_type_is_not_str_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["owner_filter"] = 1

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_bad_location_type_on_the_return_is_history_rewrite() -> None:
    for place in ("", "container", "room_environment", "booth"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = place) -> None:
            result["location_type"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = "item.return_batch"

    _mutate(conn, named)
    assert _tables(conn) == []
    conn = _private()

    def batched(result: dict[str, object]) -> None:
        result["event"] = "item.returned_to_owner"

    _mutate(conn, batched, mode="return_all")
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
        result["kind"] = "node_spawn"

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
        INSERT INTO live_node_return ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_place_or_owner_changed_is_history_rewrite() -> None:
    for index, planted_bit in (
        (7, "item.possession_changed"),
        (8, "container"),
        (9, 1),
    ):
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
    blanked = _save(conn, owner_filter=1)
    assert "stored" not in again
    assert again["event"] == "item.returned_to_owner"
    assert again["owner_changed"] is False
    assert blanked["owner_filter"] == ""
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_node_return SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_node_return")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
