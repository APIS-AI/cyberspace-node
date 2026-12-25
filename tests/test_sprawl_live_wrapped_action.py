"""A wrapped action is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_wrapped_action as live  # noqa: E402
import sprawl_wrapped_item as wrapped  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    wrap_id: str = "wrap-1",
    item_id: str = "item-1",
    owner_subject_id: str = "owner-1",
    bridge_subject_id: str = "bridge-1",
    action: str = "wear",
    lifecycle: str = "wrapped_external",
    ordinary_transfer_blocked: int = 1,
    external_active: int = 1,
    native_active: int = 0,
) -> tuple[object, ...]:
    return (
        "wrapped_action",
        wrap_id,
        item_id,
        owner_subject_id,
        bridge_subject_id,
        action,
        lifecycle,
        ordinary_transfer_blocked,
        external_active,
        native_active,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, wrap_id, item_id, owner_subject_id, bridge_subject_id, action,
    lifecycle, ordinary_transfer_blocked, external_active, native_active,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "wrap_id": "wrap-1",
        "item_id": "item-1",
        "owner_subject_id": "owner-1",
        "bridge_subject_id": "bridge-1",
        "lifecycle": "wrapped_external",
        "action": "wear",
        "external_active": True,
        "native_active": False,
        "owner_changed": False,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    fields.update(overrides)
    return live.store_wrapped_action(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_wrapped_action'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_wrapped_action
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
    original = live.check_wrapped_action

    def wrapped_check(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_wrapped_action = wrapped_check
    try:
        with pytest.raises(wrapped.WrappedItemError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_wrapped_action = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_wrapped_action

    def wrapped_check(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_wrapped_action = wrapped_check
    try:
        return _save(conn, **overrides)
    finally:
        live.check_wrapped_action = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_wrapped_action)")
    ]


def test_a_wrapped_wear_keeps_the_record_readable() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "wrapped_action"
    assert created["wrap_id"] == "wrap-1"
    assert created["item_id"] == "item-1"
    assert created["owner_subject_id"] == "owner-1"
    assert created["bridge_subject_id"] == "bridge-1"
    assert created["action"] == "wear"
    assert created["lifecycle"] == "wrapped_external"
    assert created["ordinary_transfer_blocked"] is True
    assert created["external_active"] is True
    assert created["native_active"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["item_deleted"] is False
    assert "stored" not in created
    assert "accepted" not in created
    assert "readable" not in created
    assert "joins" not in created
    assert "owner_changed" not in created
    assert _rows(conn) == [ON]
    assert _names(conn) == [
        "kind",
        "wrap_id",
        "item_id",
        "owner_subject_id",
        "bridge_subject_id",
        "action",
        "lifecycle",
        "ordinary_transfer_blocked",
        "external_active",
        "native_active",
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
        "item_deleted",
        "owner_changed",
        "balance",
        "fee",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_wrapped_action"]
    source = inspect.getsource(live)
    assert "import sprawl_live_item_wrap" not in source
    assert "store_wrap(" not in source
    assert "store_unwrap(" not in source
    assert "check_wrap_transition(" not in source
    assert "check_unwrap_transition(" not in source
    assert "import sprawl_live_item_destroy" not in source
    assert "check_item_destroy(" not in source
    assert "ObservationError" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, wrap_id="wrap-3")
    _save(conn, item_id="item-3")
    _save(conn, owner_subject_id="owner-3")
    _save(conn, bridge_subject_id="bridge-3")
    _save(conn, action="place")
    _save(
        conn,
        lifecycle="active",
        action="ordinary_transfer",
        external_active=False,
        native_active=True,
    )
    _save(
        conn,
        lifecycle="active",
        action="wear",
        external_active=False,
        native_active=True,
    )
    assert _rows(conn) == sorted(
        [
            ON,
            _row(wrap_id="wrap-3"),
            _row(item_id="item-3"),
            _row(owner_subject_id="owner-3"),
            _row(bridge_subject_id="bridge-3"),
            _row(action="place"),
            _row(
                lifecycle="active",
                action="ordinary_transfer",
                ordinary_transfer_blocked=0,
                external_active=0,
                native_active=1,
            ),
            _row(
                lifecycle="active",
                action="wear",
                ordinary_transfer_blocked=0,
                external_active=0,
                native_active=1,
            ),
        ]
    )


def test_a_whitespace_wrap_id_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, wrap_id=" ")
    assert created["wrap_id"] == " "
    assert created["action"] == "wear"
    assert created["ordinary_transfer_blocked"] is True
    assert _rows(conn) == [_row(wrap_id=" ")]


def test_a_whitespace_action_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["action"] = " "

    created = _with(conn, named)
    assert created["action"] == " "
    assert _rows(conn) == sorted([ON, _row(action=" ")])


def test_a_whitespace_lifecycle_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["lifecycle"] = " "

    created = _with(conn, named)
    assert created["lifecycle"] == " "
    assert created["ordinary_transfer_blocked"] is True
    assert _rows(conn) == sorted([ON, _row(lifecycle=" ")])


def test_an_action_outside_the_set_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["action"] = "drop"

    created = _with(conn, named)
    assert created["action"] == "drop"
    assert _rows(conn) == sorted([ON, _row(action="drop")])


def test_a_lifecycle_outside_the_set_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["lifecycle"] = "retired"

    created = _with(conn, named)
    assert created["lifecycle"] == "retired"
    assert created["ordinary_transfer_blocked"] is True
    assert created["external_active"] is True
    assert created["native_active"] is False
    assert _rows(conn) == sorted([ON, _row(lifecycle="retired")])


def test_refusals_do_not_write() -> None:
    cases = (
        ({"wrap_id": ""}, "id_missing"),
        ({"wrap_id": None}, "id_missing"),
        ({"wrap_id": _Text("wrap-1")}, "id_missing"),
        ({"wrap_id": _Text("wrap-secret")}, "id_missing"),
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"owner_subject_id": ""}, "id_missing"),
        ({"owner_subject_id": None}, "id_missing"),
        ({"owner_subject_id": _Text("owner-1")}, "id_missing"),
        ({"bridge_subject_id": ""}, "id_missing"),
        ({"bridge_subject_id": None}, "id_missing"),
        ({"bridge_subject_id": _Text("bridge-1")}, "id_missing"),
        ({"bridge_subject_id": "owner-1"}, "same_party"),
        ({"external_active": True, "native_active": True}, "two_active"),
        (
            {
                "lifecycle": "active",
                "action": "ordinary_transfer",
                "external_active": True,
                "native_active": True,
            },
            "two_active",
        ),
        ({"lifecycle": "retired"}, "bad_lifecycle"),
        ({"lifecycle": None}, "bad_lifecycle"),
        ({"lifecycle": " "}, "bad_lifecycle"),
        ({"lifecycle": _Text("wrapped_external")}, "bad_lifecycle"),
        ({"action": "drop"}, "bad_action"),
        ({"action": None}, "bad_action"),
        ({"action": " "}, "bad_action"),
        ({"action": _Text("wear")}, "bad_action"),
        ({"external_active": False}, "external_mismatch"),
        (
            {
                "lifecycle": "active",
                "action": "wear",
                "external_active": False,
                "native_active": False,
            },
            "native_mismatch",
        ),
        (
            {
                "lifecycle": "active",
                "action": "second_wrap",
                "external_active": False,
                "native_active": True,
            },
            "not_wrapped",
        ),
        ({"action": "ordinary_transfer"}, "ordinary_transfer_blocked"),
        ({"action": "second_wrap"}, "two_wraps"),
        ({"holds_sol": True}, "holds_sol"),
        ({"holds_sol": 1}, "holds_sol"),
        ({"writes_balance": True}, "server_balance"),
        ({"writes_balance": 1}, "server_balance"),
        ({"item_deleted": True}, "item_deleted"),
        ({"item_deleted": 1}, "item_deleted"),
        ({"owner_changed": True}, "owner_unchanged"),
        ({"owner_changed": 1}, "owner_unchanged"),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(wrapped.WrappedItemError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "wrap-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(wrapped.WrappedItemError) as caught:
        live.store_wrapped_action(
            None,
            wrap_id="wrap-1",
            item_id="item-1",
            owner_subject_id="owner-1",
            bridge_subject_id="bridge-1",
            lifecycle="wrapped_external",
            action="wear",
            external_active=True,
            native_active=False,
            owner_changed=False,
            item_deleted=False,
            holds_sol=False,
            writes_balance=False,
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


def test_a_missing_flag_is_history_rewrite() -> None:
    for field in (
        "ordinary_transfer_blocked",
        "external_active",
        "native_active",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_flag_whose_type_is_not_bool_is_history_rewrite() -> None:
    for field in (
        "ordinary_transfer_blocked",
        "external_active",
        "native_active",
    ):
        for planted in (0, 1, None, "true"):
            conn = _private()

            def named(
                result: dict[str, object],
                chosen: str = field,
                value: object = planted,
            ) -> None:
                result[chosen] = value

            _mutate(conn, named)
            assert _tables(conn) == []


def test_a_missing_id_on_the_return_is_history_rewrite() -> None:
    for field in (
        "wrap_id",
        "item_id",
        "owner_subject_id",
        "bridge_subject_id",
        "action",
        "lifecycle",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in (
        "wrap_id",
        "item_id",
        "owner_subject_id",
        "bridge_subject_id",
        "action",
        "lifecycle",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in (
        "wrap_id",
        "item_id",
        "owner_subject_id",
        "bridge_subject_id",
        "action",
        "lifecycle",
        "kind",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_text_whose_type_is_not_str_is_history_rewrite() -> None:
    for field in (
        "wrap_id",
        "item_id",
        "owner_subject_id",
        "bridge_subject_id",
        "action",
        "lifecycle",
    ):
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


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "item_wrap"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_accepted_bit_that_is_not_true_is_history_rewrite() -> None:
    for value in (False, 0, 1, None, "true"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["accepted"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_readable_bit_that_is_not_true_is_history_rewrite() -> None:
    for value in (False, 0, 1, None):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["readable"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_true_balance_flag_is_history_rewrite() -> None:
    for name in ("holds_sol", "writes_balance", "item_deleted", "owner_changed"):
        conn = _private()

        def named(result: dict[str, object], planted: str = name) -> None:
            result[planted] = True

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_missing_balance_flag_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["holds_sol"]
        del result["writes_balance"]
        del result["item_deleted"]

    created = _with(conn, named)
    assert "holds_sol" not in created
    assert "writes_balance" not in created
    assert "item_deleted" not in created
    assert _rows(conn) == [ON]
    assert "holds_sol" not in _names(conn)


def test_a_false_owner_changed_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["owner_changed"] = False

    created = _with(conn, named)
    assert created["owner_changed"] is False
    assert _rows(conn) == [ON]
    assert "owner_changed" not in _names(conn)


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


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    for value in (True, 0, None):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["joins"] = planted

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
        INSERT INTO live_wrapped_action ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_blocked_bit_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[7] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_external_bit_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[8] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_native_bit_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[9] = 1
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
    assert again["action"] == "wear"
    assert again["lifecycle"] == "wrapped_external"
    assert again["ordinary_transfer_blocked"] is True
    assert again["external_active"] is True
    assert again["native_active"] is False
    assert again["holds_sol"] is False
    assert again["writes_balance"] is False
    assert again["item_deleted"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_wrapped_action SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_wrapped_action")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
