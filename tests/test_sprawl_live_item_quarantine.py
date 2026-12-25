"""An item quarantine is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_governance as governance  # noqa: E402
import sprawl_live_item_quarantine as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    item_id: str = "item-1",
    actor_role: str = "node_operator",
    reason: str = "contraband",
    authority_ref: str = "auth-1",
    event: str = "item.status_changed",
    lifecycle: str = "quarantined",
    transfer_blocked: int = 1,
    exercise_blocked: int = 1,
) -> tuple[object, ...]:
    return (
        "item_quarantine",
        item_id,
        actor_role,
        reason,
        authority_ref,
        event,
        lifecycle,
        transfer_blocked,
        exercise_blocked,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, actor_role, reason, authority_ref, event, lifecycle,
    transfer_blocked, exercise_blocked, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "actor_role": "node_operator",
        "reason": "contraband",
        "authority_ref": "auth-1",
    }
    fields.update(overrides)
    return live.store_item_quarantine(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_item_quarantine'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_item_quarantine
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
    original = live.check_item_quarantine

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_quarantine = wrapped
    try:
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_item_quarantine = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_item_quarantine

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_quarantine = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_item_quarantine = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_quarantine)")
    ]


def test_a_quarantine_names_a_reason_and_an_authority() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "item_quarantine"
    assert created["item_id"] == "item-1"
    assert created["actor_role"] == "node_operator"
    assert created["reason"] == "contraband"
    assert created["authority_ref"] == "auth-1"
    assert created["event"] == "item.status_changed"
    assert created["lifecycle"] == "quarantined"
    assert created["transfer_blocked"] is True
    assert created["exercise_blocked"] is True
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
        "reason",
        "authority_ref",
        "event",
        "lifecycle",
        "transfer_blocked",
        "exercise_blocked",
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
        "balance",
        "fee",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_item_quarantine"]
    source = inspect.getsource(live)
    assert "store_item_suspend(" not in source
    assert "import sprawl_live_item_suspend" not in source
    assert "check_item_suspend(" not in source
    assert "check_item_clear(" not in source
    assert "import sprawl_live_item_governance" not in source
    assert "sprawl_node_runtime" not in source
    assert "ObservationError" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-3")
    _save(conn, actor_role="registry")
    _save(conn, reason="stolen")
    _save(conn, authority_ref="auth-2")
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id="item-3"),
            _row(actor_role="registry"),
            _row(reason="stolen"),
            _row(authority_ref="auth-2"),
        ]
    )


def test_a_whitespace_item_id_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, item_id=" ")
    assert created["item_id"] == " "
    assert created["event"] == "item.status_changed"
    assert created["lifecycle"] == "quarantined"
    assert _rows(conn) == [_row(item_id=" ")]


def test_a_whitespace_reason_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, reason=" ")
    assert created["reason"] == " "
    assert created["transfer_blocked"] is True
    assert _rows(conn) == [_row(reason=" ")]


def test_a_whitespace_authority_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, authority_ref=" ")
    assert created["authority_ref"] == " "
    assert created["exercise_blocked"] is True
    assert _rows(conn) == [_row(authority_ref=" ")]


def test_a_whitespace_role_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = " "

    created = _with(conn, named)
    assert created["actor_role"] == " "
    assert _rows(conn) == sorted([ON, _row(actor_role=" ")])


def test_a_role_outside_the_set_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = "owner"

    created = _with(conn, named)
    assert created["actor_role"] == "owner"
    assert _rows(conn) == sorted([ON, _row(actor_role="owner")])


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"item_id": _Text("quarantine-secret")}, "id_missing"),
        ({"actor_role": ""}, "quarantine_denied"),
        ({"actor_role": None}, "quarantine_denied"),
        ({"actor_role": _Text("node_operator")}, "quarantine_denied"),
        ({"actor_role": " "}, "quarantine_denied"),
        ({"actor_role": "owner"}, "quarantine_denied"),
        ({"actor_role": "guest"}, "quarantine_denied"),
        ({"actor_role": 1}, "quarantine_denied"),
        ({"actor_role": True}, "quarantine_denied"),
        ({"reason": ""}, "reason_missing"),
        ({"reason": None}, "reason_missing"),
        ({"reason": _Text("contraband")}, "reason_missing"),
        ({"reason": 1}, "reason_missing"),
        ({"reason": True}, "reason_missing"),
        ({"reason": False}, "reason_missing"),
        ({"authority_ref": ""}, "authority_missing"),
        ({"authority_ref": None}, "authority_missing"),
        ({"authority_ref": _Text("auth-1")}, "authority_missing"),
        ({"authority_ref": 1}, "authority_missing"),
        ({"authority_ref": True}, "authority_missing"),
        ({"authority_ref": False}, "authority_missing"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "quarantine-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(governance.ItemGovernanceError) as caught:
        live.store_item_quarantine(
            None,
            item_id="item-1",
            actor_role="node_operator",
            reason="contraband",
            authority_ref="auth-1",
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


def test_a_missing_event_still_records_as_status_changed() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["event"]

    created = _with(conn, named)
    assert "event" not in created
    assert _rows(conn) == [ON]


def test_a_missing_lifecycle_still_records_as_quarantined() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["lifecycle"]

    created = _with(conn, named)
    assert "lifecycle" not in created
    assert _rows(conn) == [ON]


def test_a_missing_transfer_block_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["transfer_blocked"]

    created = _with(conn, named)
    assert "transfer_blocked" not in created
    assert _rows(conn) == [ON]


def test_a_missing_exercise_block_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["exercise_blocked"]

    created = _with(conn, named)
    assert "exercise_blocked" not in created
    assert _rows(conn) == [ON]


def test_a_missing_balance_flag_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["holds_sol"]
        del result["writes_balance"]

    created = _with(conn, named)
    assert "holds_sol" not in created
    assert "writes_balance" not in created
    assert _rows(conn) == [ON]
    assert "holds_sol" not in _names(conn)
    assert "writes_balance" not in _names(conn)


def test_a_false_balance_flag_stays_off_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert _rows(conn) == [ON]
    assert "holds_sol" not in _names(conn)
    assert "writes_balance" not in _names(conn)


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
    for field in ("item_id", "actor_role", "reason", "authority_ref"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in ("item_id", "actor_role", "reason", "authority_ref"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "actor_role",
        "reason",
        "authority_ref",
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
    for field in ("item_id", "actor_role", "reason", "authority_ref"):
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
    for event in ("", "item.destroyed", "item.quantity_merged", " "):
        conn = _private()

        def named(result: dict[str, object], chosen: str = event) -> None:
            result["event"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_lifecycle_is_history_rewrite() -> None:
    for lifecycle in ("", "active", "suspended"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = lifecycle) -> None:
            result["lifecycle"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "item_suspend"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_block_that_is_not_true_is_history_rewrite() -> None:
    for field in ("transfer_blocked", "exercise_blocked"):
        for value in (False, 0, 1, None, "true"):
            conn = _private()

            def named(
                result: dict[str, object],
                chosen: str = field,
                planted: object = value,
            ) -> None:
                result[chosen] = planted

            _mutate(conn, named)
            assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    for value in (True, 0, None):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["joins"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_balance_flag_that_is_not_false_is_history_rewrite() -> None:
    for name in ("holds_sol", "writes_balance"):
        for value in (True, 0, None, "false"):
            conn = _private()

            def named(
                result: dict[str, object],
                planted_name: str = name,
                planted: object = value,
            ) -> None:
                result[planted_name] = planted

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
        INSERT INTO live_item_quarantine ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[5] = "item.other"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_lifecycle_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[6] = "active"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_transfer_block_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[7] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_exercise_block_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[8] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_four_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert "stored" not in again
    assert again["event"] == "item.status_changed"
    assert again["lifecycle"] == "quarantined"
    assert again["transfer_blocked"] is True
    assert again["exercise_blocked"] is True
    assert again["actor_role"] == "node_operator"
    assert again["reason"] == "contraband"
    assert again["authority_ref"] == "auth-1"
    assert again["holds_sol"] is False
    assert again["writes_balance"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_item_quarantine SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_item_quarantine")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
