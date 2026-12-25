"""An item suspend is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_governance as governance  # noqa: E402
import sprawl_live_item_suspend as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    item_id: str = "item-1",
    actor_role: str = "owner",
    action: str = "inspect",
    event: str = "",
    lifecycle: str = "suspended",
    allowed: int = 1,
) -> tuple[object, ...]:
    return (
        "item_suspend",
        item_id,
        actor_role,
        action,
        event,
        lifecycle,
        allowed,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, actor_role, action, event, lifecycle, allowed, accepted,
    readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "actor_role": "owner",
        "action": "inspect",
    }
    fields.update(overrides)
    return live.store_item_suspend(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_item_suspend'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_item_suspend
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
    original = live.check_item_suspend

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_suspend = wrapped
    try:
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_item_suspend = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_item_suspend

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_suspend = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_item_suspend = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_suspend)")
    ]


def test_a_suspend_says_what_the_item_still_allows() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "item_suspend"
    assert created["item_id"] == "item-1"
    assert created["actor_role"] == "owner"
    assert created["action"] == "inspect"
    assert created["event"] == ""
    assert created["lifecycle"] == "suspended"
    assert created["allowed"] is True
    assert created["exercised"] is False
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
        "actor_role",
        "action",
        "event",
        "lifecycle",
        "allowed",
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
        "exercised",
        "balance",
        "fee",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_item_suspend"]
    source = inspect.getsource(live)
    assert "store_stack_merge(" not in source
    assert "import sprawl_live_stack_merge" not in source
    assert "check_stack_merge(" not in source
    assert "check_item_quarantine(" not in source
    assert "import sprawl_live_item_governance" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-3")
    _save(conn, actor_role="node_operator")
    _save(conn, actor_role="registry")
    _save(conn, action="place")
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id="item-3"),
            _row(actor_role="node_operator"),
            _row(actor_role="registry"),
            _row(action="place"),
        ]
    )


def test_a_whitespace_item_id_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, item_id=" ")
    assert created["item_id"] == " "
    assert created["event"] == ""
    assert created["lifecycle"] == "suspended"
    assert _rows(conn) == [_row(item_id=" ")]


def test_a_whitespace_role_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = " "

    created = _with(conn, named)
    assert created["actor_role"] == " "
    assert _rows(conn) == sorted([ON, _row(actor_role=" ")])


def test_a_whitespace_action_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["action"] = " "

    created = _with(conn, named)
    assert created["action"] == " "
    assert _rows(conn) == sorted([ON, _row(action=" ")])


def test_a_role_outside_the_set_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = "guest"

    created = _with(conn, named)
    assert created["actor_role"] == "guest"
    assert _rows(conn) == sorted([ON, _row(actor_role="guest")])


def test_an_action_outside_the_set_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["action"] = "drop"

    created = _with(conn, named)
    assert created["action"] == "drop"
    assert _rows(conn) == sorted([ON, _row(action="drop")])


def test_a_blocked_action_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def transfer(result: dict[str, object]) -> None:
        result["action"] = "transfer"

    created = _with(conn, transfer)
    assert created["action"] == "transfer"

    def exercise(result: dict[str, object]) -> None:
        result["action"] = "exercise"

    created = _with(conn, exercise)
    assert created["action"] == "exercise"

    def placed(result: dict[str, object]) -> None:
        result["actor_role"] = "node_operator"
        result["action"] = "place"

    created = _with(conn, placed)
    assert created["actor_role"] == "node_operator"
    assert created["action"] == "place"
    assert _rows(conn) == sorted(
        [
            ON,
            _row(action="transfer"),
            _row(action="exercise"),
            _row(actor_role="node_operator", action="place"),
        ]
    )


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"item_id": _Text("suspend-secret")}, "id_missing"),
        ({"actor_role": ""}, "suspend_denied"),
        ({"actor_role": None}, "suspend_denied"),
        ({"actor_role": _Text("owner")}, "suspend_denied"),
        ({"actor_role": " "}, "suspend_denied"),
        ({"actor_role": "guest"}, "suspend_denied"),
        ({"actor_role": 1}, "suspend_denied"),
        ({"actor_role": True}, "suspend_denied"),
        ({"action": ""}, "bad_action"),
        ({"action": None}, "bad_action"),
        ({"action": _Text("inspect")}, "bad_action"),
        ({"action": " "}, "bad_action"),
        ({"action": "drop"}, "bad_action"),
        ({"action": 1}, "bad_action"),
        ({"action": True}, "bad_action"),
        ({"action": False}, "bad_action"),
        ({"action": "transfer"}, "transfer_blocked"),
        ({"action": "exercise"}, "exercise_blocked"),
        ({"actor_role": "node_operator", "action": "place"}, "place_blocked"),
        ({"actor_role": "registry", "action": "place"}, "place_blocked"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "suspend-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(governance.ItemGovernanceError) as caught:
        live.store_item_suspend(
            None,
            item_id="item-1",
            actor_role="owner",
            action="inspect",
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


def test_a_missing_event_still_records_as_the_empty_string() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["event"]

    created = _with(conn, named)
    assert "event" not in created
    assert _rows(conn) == [ON]


def test_a_missing_lifecycle_still_records_as_suspended() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["lifecycle"]

    created = _with(conn, named)
    assert "lifecycle" not in created
    assert _rows(conn) == [ON]


def test_a_missing_allowed_bit_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["allowed"]

    created = _with(conn, named)
    assert "allowed" not in created
    assert _rows(conn) == [ON]


def test_a_missing_exercised_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["exercised"]

    created = _with(conn, named)
    assert "exercised" not in created
    assert _rows(conn) == [ON]
    assert "exercised" not in _names(conn)


def test_a_false_exercised_stays_off_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert created["exercised"] is False
    assert _rows(conn) == [ON]
    assert "exercised" not in _names(conn)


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
    for field in ("item_id", "actor_role", "action"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in ("item_id", "actor_role", "action"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "actor_role",
        "action",
        "kind",
        "event",
        "lifecycle",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_text_whose_type_is_not_str_is_history_rewrite() -> None:
    for field in ("item_id", "actor_role", "action"):
        for planted in (True, False, 1, None, 1.0):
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
    for event in ("item.status_changed", "item.quantity_split", " "):
        conn = _private()

        def named(result: dict[str, object], chosen: str = event) -> None:
            result["event"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_lifecycle_is_history_rewrite() -> None:
    for lifecycle in ("", "active", "quarantined"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = lifecycle) -> None:
            result["lifecycle"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "item_quarantine"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_allowed_that_is_not_true_is_history_rewrite() -> None:
    for value in (False, 0, 1, None, "true"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["allowed"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_exercised_that_is_not_false_is_history_rewrite() -> None:
    for value in (True, 0, None, "false"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["exercised"] = planted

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
        INSERT INTO live_item_suspend ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[4] = "item.other"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_lifecycle_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[5] = "active"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_allowed_for_the_same_three_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[6] = 0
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
    assert again["event"] == ""
    assert again["lifecycle"] == "suspended"
    assert again["allowed"] is True
    assert again["exercised"] is False
    assert again["actor_role"] == "owner"
    assert again["action"] == "inspect"
    assert again["holds_sol"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_item_suspend SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_item_suspend")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
