"""An item lifecycle is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_instance as item  # noqa: E402
import sprawl_live_item_lifecycle as live  # noqa: E402


class _Text(str):
    pass


_PAIRS = (
    ("active", "suspended", 0, "item.status_changed"),
    ("active", "quarantined", 0, "item.status_changed"),
    ("active", "wrapped_external", 1, "item.status_changed"),
    ("active", "destroyed", 0, "item.destroyed"),
    ("suspended", "active", 0, "item.status_changed"),
    ("suspended", "quarantined", 0, "item.status_changed"),
    ("suspended", "destroyed", 0, "item.destroyed"),
    ("quarantined", "active", 0, "item.status_changed"),
    ("quarantined", "suspended", 0, "item.status_changed"),
    ("quarantined", "destroyed", 0, "item.destroyed"),
    ("wrapped_external", "active", 0, "item.status_changed"),
    ("wrapped_external", "destroyed", 0, "item.destroyed"),
)


def _row(
    from_state: str,
    to_state: str,
    *,
    item_id: str = "item-1",
) -> tuple[object, ...]:
    blocked = 1 if to_state == "wrapped_external" else 0
    event = "item.destroyed" if to_state == "destroyed" else "item.status_changed"
    return (
        "item_lifecycle",
        item_id,
        from_state,
        to_state,
        event,
        blocked,
        1,
        0,
        1,
        1,
    )


ON = _row("active", "suspended")

_COLUMNS = """
    kind, item_id, from_state, to_state, event, ordinary_transfer_blocked,
    record_kept, deleted, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "from_state": "active",
        "to_state": "suspended",
        "authorized": True,
        "is_fungible_changed": False,
        "ordinary_transfer": False,
    }
    fields.update(overrides)
    return live.store_item_lifecycle(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_item_lifecycle'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_item_lifecycle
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
    original = live.check_item_lifecycle

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_lifecycle = wrapped
    try:
        with pytest.raises(item.ItemInstanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_item_lifecycle = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_item_lifecycle

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_lifecycle = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_item_lifecycle = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_lifecycle)")
    ]


def test_a_status_change_keeps_the_record() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "item_lifecycle"
    assert created["event"] == "item.status_changed"
    assert created["item_id"] == "item-1"
    assert created["from_state"] == "active"
    assert created["to_state"] == "suspended"
    assert created["ordinary_transfer_blocked"] is False
    assert created["record_kept"] is True
    assert created["deleted"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "authorized" not in created
    assert "is_fungible_changed" not in created
    assert "ordinary_transfer" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "item_id",
        "from_state",
        "to_state",
        "event",
        "ordinary_transfer_blocked",
        "record_kept",
        "deleted",
        "accepted",
        "readable",
    ]
    assert "joins" not in _names(conn)
    assert "holds_sol" not in _names(conn)
    assert "authorized" not in _names(conn)
    assert "balance" not in _names(conn)
    assert "fee" not in _names(conn)
    assert _tables(conn) == ["live_item_lifecycle"]


def test_each_accepted_pair_is_a_row() -> None:
    conn = _private()
    for source, target, blocked, event in _PAIRS:
        created = _save(
            conn,
            from_state=source,
            to_state=target,
            ordinary_transfer=False,
        )
        assert created["from_state"] == source
        assert created["to_state"] == target
        assert created["event"] == event
        assert created["ordinary_transfer_blocked"] is (blocked == 1)
        assert created["record_kept"] is True
        assert created["deleted"] is False
    assert _rows(conn) == sorted(
        _row(source, target) for source, target, _blocked, _event in _PAIRS
    )


def test_going_to_wrapped_external_blocks_ordinary_transfer() -> None:
    conn = _private()
    created = _save(
        conn,
        to_state="wrapped_external",
        ordinary_transfer=True,
    )
    assert created["ordinary_transfer_blocked"] is True
    assert created["event"] == "item.status_changed"
    assert _rows(conn) == [_row("active", "wrapped_external")]


def test_leaving_wrapped_external_does_not_block() -> None:
    conn = _private()
    created = _save(
        conn,
        from_state="wrapped_external",
        to_state="active",
        ordinary_transfer=False,
    )
    assert created["ordinary_transfer_blocked"] is False
    assert created["event"] == "item.status_changed"
    destroyed = _save(
        conn,
        from_state="wrapped_external",
        to_state="destroyed",
        ordinary_transfer=False,
    )
    assert destroyed["ordinary_transfer_blocked"] is False
    assert destroyed["event"] == "item.destroyed"
    assert _rows(conn) == [
        _row("wrapped_external", "active"),
        _row("wrapped_external", "destroyed"),
    ]


def test_a_transfer_that_is_not_true_does_not_refuse_a_leave() -> None:
    for transfer in (False, None, 0, 1, "no"):
        conn = _private()
        created = _save(
            conn,
            from_state="wrapped_external",
            to_state="active",
            ordinary_transfer=transfer,
        )
        assert created["ordinary_transfer_blocked"] is False
        assert _rows(conn) == [_row("wrapped_external", "active")]


def test_a_different_item_or_state_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-2")
    _save(conn, from_state="suspended", to_state="active")
    _save(conn, to_state="quarantined")
    _save(conn, item_id=" ")
    assert _rows(conn) == sorted(
        [
            _row("active", "suspended", item_id=" "),
            ON,
            _row("active", "quarantined"),
            _row("suspended", "active"),
            _row("active", "suspended", item_id="item-2"),
        ]
    )


def test_a_pair_outside_the_check_still_records() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["from_state"] = "destroyed"
        result["to_state"] = "active"

    created = _with(conn, named)
    assert created["from_state"] == "destroyed"
    assert created["to_state"] == "active"
    assert created["event"] == "item.status_changed"
    assert _rows(conn) == [_row("destroyed", "active")]


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"from_state": ""}, "bad_state"),
        ({"from_state": "lifecycle-secret"}, "bad_state"),
        ({"from_state": None}, "bad_state"),
        ({"to_state": "Active"}, "bad_state"),
        ({"to_state": "wrapped"}, "bad_state"),
        ({"from_state": "active", "to_state": "active"}, "bad_transition"),
        (
            {"from_state": "destroyed", "to_state": "active"},
            "bad_transition",
        ),
        ({"authorized": False}, "unauthorized"),
        ({"authorized": None}, "unauthorized"),
        ({"authorized": 1}, "unauthorized"),
        ({"is_fungible_changed": True}, "fungible_immutable"),
        ({"is_fungible_changed": None}, "fungible_immutable"),
        ({"is_fungible_changed": 0}, "fungible_immutable"),
        (
            {
                "from_state": "wrapped_external",
                "to_state": "active",
                "ordinary_transfer": True,
            },
            "transfer_blocked",
        ),
        (
            {
                "from_state": "wrapped_external",
                "to_state": "destroyed",
                "ordinary_transfer": True,
            },
            "transfer_blocked",
        ),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(item.ItemInstanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "lifecycle-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(item.ItemInstanceError) as caught:
        live.store_item_lifecycle(
            None,
            item_id="item-1",
            from_state="active",
            to_state="suspended",
            authorized=True,
            is_fungible_changed=False,
            ordinary_transfer=False,
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("kind")

    created = _with(conn, named)
    assert "kind" not in created
    assert _rows(conn) == [ON]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _with(conn, named)
    assert _rows(conn) == [ON]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("readable", None)

    _with(conn, named)
    assert _rows(conn) == [ON]


def test_a_missing_event_still_records_as_that_string() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("event")

    changed = _with(conn, named)
    assert "event" not in changed
    destroyed = _with(conn, named, to_state="destroyed")
    assert "event" not in destroyed
    assert _rows(conn) == sorted([ON, _row("active", "destroyed")])


def test_a_missing_blocked_bit_still_records_as_that_bit() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("ordinary_transfer_blocked")

    changed = _with(conn, named)
    assert "ordinary_transfer_blocked" not in changed
    wrapped = _with(conn, named, to_state="wrapped_external")
    assert "ordinary_transfer_blocked" not in wrapped
    assert _rows(conn) == [ON, _row("active", "wrapped_external")]


def test_a_missing_record_kept_still_records_as_true() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("record_kept")

    created = _with(conn, named)
    assert "record_kept" not in created
    assert _rows(conn) == [ON]


def test_a_missing_deleted_still_records_as_false() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("deleted")

    created = _with(conn, named)
    assert "deleted" not in created
    assert _rows(conn) == [ON]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("joins", None)

    created = _with(conn, named)
    assert "joins" not in created
    assert _rows(conn) == [ON]
    assert "joins" not in _names(conn)


def test_a_missing_id_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result.pop("item_id")

    _mutate(conn, named)

    def empty(result: dict[str, object]) -> None:
        result["item_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["item_id"] = _Text("item-1")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_state_on_the_return_is_history_rewrite() -> None:
    conn = _private()
    for field, planted in (
        ("from_state", ""),
        ("from_state", " "),
        ("from_state", "gone"),
        ("from_state", _Text("active")),
        ("to_state", ""),
        ("to_state", "wrapped"),
        ("to_state", _Text("suspended")),
    ):

        def named(result: dict[str, object], field: str = field, planted: object = planted) -> None:
            result[field] = planted

        _mutate(conn, named)
    assert _tables(conn) == []


def test_a_whitespace_item_is_its_own_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["item_id"] = " "

    created = _with(conn, named)
    assert created["item_id"] == " "
    assert _rows(conn) == [_row("active", "suspended", item_id=" ")]


def test_a_wrong_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = "item.destroyed"

    _mutate(conn, named)

    def destroyed(result: dict[str, object]) -> None:
        result["to_state"] = "destroyed"
        result["event"] = "item.status_changed"

    _mutate(conn, destroyed)

    def subclass(result: dict[str, object]) -> None:
        result["event"] = _Text("item.status_changed")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_blocked_bit_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["ordinary_transfer_blocked"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["ordinary_transfer_blocked"] = 0

    _mutate(conn, counted)

    def wrapped(result: dict[str, object]) -> None:
        result["to_state"] = "wrapped_external"
        result["ordinary_transfer_blocked"] = False

    _mutate(conn, wrapped)
    assert _tables(conn) == []


def test_a_false_record_kept_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["record_kept"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["record_kept"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_deleted_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["deleted"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["deleted"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "item_created"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("item_lifecycle")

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
    assert _tables(conn) == []


def test_a_planted_input_is_history_rewrite() -> None:
    conn = _private()
    for field, planted in (
        ("authorized", True),
        ("is_fungible_changed", False),
        ("ordinary_transfer", "lifecycle-secret"),
    ):

        def named(
            result: dict[str, object],
            field: str = field,
            planted: object = planted,
        ) -> None:
            result[field] = planted

        _mutate(conn, named)
    assert _tables(conn) == []
    assert "lifecycle-secret" not in repr(_rows(conn))


def test_a_null_planted_input_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["authorized"] = None
        result["is_fungible_changed"] = None
        result["ordinary_transfer"] = None

    created = _with(conn, named)
    assert created["authorized"] is None
    assert created["is_fungible_changed"] is None
    assert created["ordinary_transfer"] is None
    assert _rows(conn) == [ON]
    assert "authorized" not in _names(conn)
    assert "is_fungible_changed" not in _names(conn)
    assert "ordinary_transfer" not in _names(conn)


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
        INSERT INTO live_item_lifecycle ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_bit_for_the_same_three_is_history_rewrite() -> None:
    for index, planted_bit in (
        (4, "item.destroyed"),
        (5, 1),
        (6, 0),
        (7, 1),
    ):
        conn = _private()
        planted = list(ON)
        planted[index] = planted_bit
        before = _plant(conn, planted)
        _mutate(conn, lambda result: None)
        assert "\n".join(conn.iterdump()) == before
        assert _rows(conn) == [tuple(planted)]


def test_the_same_three_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert "stored" not in again
    assert again["event"] == "item.status_changed"
    assert again["record_kept"] is True
    assert again["deleted"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_item_lifecycle SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_item_lifecycle")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
