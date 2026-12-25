"""An item clear is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_governance as governance  # noqa: E402
import sprawl_live_item_clear as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    item_id: str = "item-1",
    from_lifecycle: str = "quarantined",
    to_lifecycle: str = "active",
    imposer_role: str = "node_operator",
    actor_role: str = "registry",
    dispute_resolved: int = 0,
    event: str = "item.status_changed",
    lifecycle: str = "active",
    record_kept: int = 1,
) -> tuple[object, ...]:
    return (
        "item_clear",
        item_id,
        from_lifecycle,
        to_lifecycle,
        imposer_role,
        actor_role,
        dispute_resolved,
        event,
        lifecycle,
        record_kept,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, from_lifecycle, to_lifecycle, imposer_role, actor_role,
    dispute_resolved, event, lifecycle, record_kept, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "from_lifecycle": "quarantined",
        "to_lifecycle": "active",
        "imposer_role": "node_operator",
        "actor_role": "registry",
        "dispute_resolved": False,
    }
    fields.update(overrides)
    return live.store_item_clear(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_item_clear'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_item_clear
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
    original = live.check_item_clear

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_clear = wrapped
    try:
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_item_clear = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_item_clear

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_clear = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_item_clear = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_clear)")
    ]


def test_a_clear_lifts_or_resolves_and_the_record_stays() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "item_clear"
    assert created["item_id"] == "item-1"
    assert created["from_lifecycle"] == "quarantined"
    assert created["to_lifecycle"] == "active"
    assert created["imposer_role"] == "node_operator"
    assert created["actor_role"] == "registry"
    assert created["dispute_resolved"] is False
    assert created["event"] == "item.status_changed"
    assert created["lifecycle"] == "active"
    assert created["record_kept"] is True
    assert created["deleted"] is False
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
        "from_lifecycle",
        "to_lifecycle",
        "imposer_role",
        "actor_role",
        "dispute_resolved",
        "event",
        "lifecycle",
        "record_kept",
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
        "deleted",
        "balance",
        "fee",
    ):
        assert name not in _names(conn)
    assert _tables(conn) == ["live_item_clear"]
    source = inspect.getsource(live)
    assert "store_item_quarantine(" not in source
    assert "import sprawl_live_item_quarantine" not in source
    assert "check_item_quarantine(" not in source
    assert "check_item_destroy(" not in source
    assert "import sprawl_live_item_governance" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-3")
    _save(conn, from_lifecycle="suspended")
    _save(conn, to_lifecycle="suspended")
    _save(conn, imposer_role="owner", actor_role="owner")
    _save(conn, actor_role="node_operator")
    _save(conn, dispute_resolved=True)
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id="item-3"),
            _row(from_lifecycle="suspended"),
            _row(to_lifecycle="suspended", lifecycle="suspended"),
            _row(imposer_role="owner", actor_role="owner"),
            _row(actor_role="node_operator"),
            _row(dispute_resolved=1),
        ]
    )


def test_a_destroyed_target_records_the_destroyed_event() -> None:
    conn = _private()
    created = _save(conn, to_lifecycle="destroyed")
    assert created["event"] == "item.destroyed"
    assert created["lifecycle"] == "destroyed"
    assert created["to_lifecycle"] == "destroyed"
    assert created["record_kept"] is True
    assert created["deleted"] is False
    assert created["holds_sol"] is False
    assert _rows(conn) == [
        _row(
            to_lifecycle="destroyed",
            event="item.destroyed",
            lifecycle="destroyed",
        )
    ]


def test_a_suspension_clears_to_active() -> None:
    conn = _private()
    created = _save(
        conn,
        from_lifecycle="suspended",
        imposer_role="owner",
        actor_role="owner",
    )
    assert created["from_lifecycle"] == "suspended"
    assert created["event"] == "item.status_changed"
    assert created["lifecycle"] == "active"
    assert _rows(conn) == [
        _row(from_lifecycle="suspended", imposer_role="owner", actor_role="owner")
    ]


def test_an_equal_rank_is_accepted() -> None:
    conn = _private()
    created = _save(conn, actor_role="node_operator")
    assert created["actor_role"] == "node_operator"
    assert created["dispute_resolved"] is False
    assert _rows(conn) == [_row(actor_role="node_operator")]


def test_a_resolved_dispute_skips_the_rank_check() -> None:
    conn = _private()
    created = _save(conn, actor_role="owner", dispute_resolved=True)
    assert created["actor_role"] == "owner"
    assert created["dispute_resolved"] is True
    assert created["event"] == "item.status_changed"
    assert _rows(conn) == [_row(actor_role="owner", dispute_resolved=1)]


def test_true_and_false_dispute_bits_are_different_rows() -> None:
    conn = _private()
    _save(conn)
    _save(conn, dispute_resolved=True)
    assert _rows(conn) == sorted([ON, _row(dispute_resolved=1)])


def test_a_whitespace_item_id_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, item_id=" ")
    assert created["item_id"] == " "
    assert created["event"] == "item.status_changed"
    assert created["lifecycle"] == "active"
    assert _rows(conn) == [_row(item_id=" ")]


def test_a_whitespace_from_lifecycle_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["from_lifecycle"] = " "

    created = _with(conn, named)
    assert created["from_lifecycle"] == " "
    assert _rows(conn) == sorted([ON, _row(from_lifecycle=" ")])


def test_a_whitespace_to_lifecycle_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["to_lifecycle"] = " "

    created = _with(conn, named)
    assert created["to_lifecycle"] == " "
    assert _rows(conn) == sorted([ON, _row(to_lifecycle=" ")])


def test_a_whitespace_imposer_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["imposer_role"] = " "

    created = _with(conn, named)
    assert created["imposer_role"] == " "
    assert _rows(conn) == sorted([ON, _row(imposer_role=" ")])


def test_a_whitespace_actor_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = " "

    created = _with(conn, named)
    assert created["actor_role"] == " "
    assert _rows(conn) == sorted([ON, _row(actor_role=" ")])


def test_a_whitespace_role_on_a_resolved_dispute_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, actor_role=" ", dispute_resolved=True)
    assert created["actor_role"] == " "
    assert created["dispute_resolved"] is True
    assert _rows(conn) == [_row(actor_role=" ", dispute_resolved=1)]


def test_a_state_outside_the_set_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["from_lifecycle"] = "active"

    created = _with(conn, named)
    assert created["from_lifecycle"] == "active"
    assert _rows(conn) == sorted([ON, _row(from_lifecycle="active")])


def test_a_target_outside_the_set_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["to_lifecycle"] = "quarantined"

    created = _with(conn, named)
    assert created["to_lifecycle"] == "quarantined"
    assert _rows(conn) == sorted([ON, _row(to_lifecycle="quarantined")])


def test_a_lower_rank_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = "owner"

    created = _with(conn, named)
    assert created["actor_role"] == "owner"
    assert created["dispute_resolved"] is False
    assert _rows(conn) == sorted([ON, _row(actor_role="owner")])


def test_a_role_outside_the_set_on_a_resolved_dispute_is_another_row() -> None:
    conn = _private()
    _save(conn)
    created = _save(conn, actor_role="guest", dispute_resolved=True)
    assert created["actor_role"] == "guest"
    assert _rows(conn) == sorted(
        [ON, _row(actor_role="guest", dispute_resolved=1)]
    )


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"item_id": _Text("clear-secret")}, "id_missing"),
        ({"from_lifecycle": ""}, "bad_state"),
        ({"from_lifecycle": None}, "bad_state"),
        ({"from_lifecycle": _Text("quarantined")}, "bad_state"),
        ({"from_lifecycle": " "}, "bad_state"),
        ({"from_lifecycle": "active"}, "bad_state"),
        ({"from_lifecycle": 1}, "bad_state"),
        ({"from_lifecycle": True}, "bad_state"),
        (
            {"from_lifecycle": "suspended", "to_lifecycle": "destroyed"},
            "bad_transition",
        ),
        (
            {"from_lifecycle": "suspended", "to_lifecycle": "suspended"},
            "bad_transition",
        ),
        (
            {"from_lifecycle": "suspended", "to_lifecycle": "quarantined"},
            "bad_transition",
        ),
        ({"from_lifecycle": "suspended", "to_lifecycle": ""}, "bad_transition"),
        (
            {"from_lifecycle": "suspended", "to_lifecycle": None},
            "bad_transition",
        ),
        ({"from_lifecycle": "suspended", "to_lifecycle": " "}, "bad_transition"),
        ({"to_lifecycle": "quarantined"}, "bad_transition"),
        ({"to_lifecycle": ""}, "bad_transition"),
        ({"to_lifecycle": None}, "bad_transition"),
        ({"to_lifecycle": " "}, "bad_transition"),
        ({"to_lifecycle": _Text("active")}, "bad_transition"),
        ({"to_lifecycle": 1}, "bad_transition"),
        ({"to_lifecycle": True}, "bad_transition"),
        ({"actor_role": "owner"}, "authority_low"),
        ({"actor_role": ""}, "authority_low"),
        ({"actor_role": None}, "authority_low"),
        ({"actor_role": _Text("registry")}, "authority_low"),
        ({"actor_role": " "}, "authority_low"),
        ({"actor_role": "guest"}, "authority_low"),
        ({"actor_role": 1}, "authority_low"),
        ({"actor_role": True}, "authority_low"),
        ({"imposer_role": ""}, "authority_low"),
        ({"imposer_role": None}, "authority_low"),
        ({"imposer_role": _Text("node_operator")}, "authority_low"),
        ({"imposer_role": " "}, "authority_low"),
        ({"imposer_role": "guest"}, "authority_low"),
        ({"imposer_role": 1}, "authority_low"),
        (
            {"dispute_resolved": False, "actor_role": "owner"},
            "authority_low",
        ),
        ({"dispute_resolved": None, "actor_role": "owner"}, "authority_low"),
        ({"dispute_resolved": 1, "actor_role": "owner"}, "authority_low"),
        ({"dispute_resolved": 0, "actor_role": "owner"}, "authority_low"),
        (
            {
                "from_lifecycle": "suspended",
                "actor_role": "owner",
            },
            "authority_low",
        ),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "clear-secret" not in repr(_rows(conn))


def test_a_string_subclass_target_on_a_suspension_writes_nothing() -> None:
    conn = _private()
    with pytest.raises(governance.ItemGovernanceError) as caught:
        _save(
            conn,
            from_lifecycle="suspended",
            to_lifecycle=_Text("active"),
            imposer_role="owner",
            actor_role="owner",
        )
    assert caught.value.code == "history_rewrite"
    assert _tables(conn) == []


def test_a_resolved_dispute_with_a_bad_role_writes_nothing() -> None:
    cases = (
        {"actor_role": ""},
        {"actor_role": None},
        {"actor_role": _Text("owner")},
        {"actor_role": 1},
        {"imposer_role": ""},
        {"imposer_role": None},
        {"imposer_role": _Text("node_operator")},
        {"imposer_role": True},
    )
    for overrides in cases:
        conn = _private()
        fields = {"dispute_resolved": True}
        fields.update(overrides)
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **fields)
        assert caught.value.code == "history_rewrite"
        assert _tables(conn) == []


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(governance.ItemGovernanceError) as caught:
        live.store_item_clear(
            None,
            item_id="item-1",
            from_lifecycle="quarantined",
            to_lifecycle="active",
            imposer_role="node_operator",
            actor_role="registry",
            dispute_resolved=False,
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


def test_a_missing_record_kept_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["record_kept"]

    created = _with(conn, named)
    assert "record_kept" not in created
    assert _rows(conn) == [ON]


def test_a_missing_deleted_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["deleted"]

    created = _with(conn, named)
    assert "deleted" not in created
    assert _rows(conn) == [ON]
    assert "deleted" not in _names(conn)


def test_a_false_deleted_stays_off_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert created["deleted"] is False
    assert _rows(conn) == [ON]
    assert "deleted" not in _names(conn)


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
        "from_lifecycle",
        "to_lifecycle",
        "imposer_role",
        "actor_role",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "from_lifecycle",
        "to_lifecycle",
        "imposer_role",
        "actor_role",
    ):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in (
        "item_id",
        "from_lifecycle",
        "to_lifecycle",
        "imposer_role",
        "actor_role",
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
    for field in (
        "item_id",
        "from_lifecycle",
        "to_lifecycle",
        "imposer_role",
        "actor_role",
        "lifecycle",
        "event",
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


def test_a_missing_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["event"]

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_missing_lifecycle_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["lifecycle"]

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_empty_event_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = ""

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_empty_lifecycle_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["lifecycle"] = ""

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_bad_event_is_history_rewrite() -> None:
    for event in ("item.quantity_split", " ", "item.other"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = event) -> None:
            result["event"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_missing_dispute_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["dispute_resolved"]

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_dispute_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    for planted in (0, 1, None, "true"):
        conn = _private()

        def named(result: dict[str, object], value: object = planted) -> None:
            result["dispute_resolved"] = value

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_whitespace_lifecycle_on_a_new_six_is_stored() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["lifecycle"] = " "

    created = _with(conn, named)
    assert created["lifecycle"] == " "
    assert _rows(conn) == [_row(lifecycle=" ")]


def test_a_lifecycle_that_differs_from_the_target_still_records() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["lifecycle"] = "suspended"

    created = _with(conn, named)
    assert created["lifecycle"] == "suspended"
    assert created["to_lifecycle"] == "active"
    assert _rows(conn) == [_row(lifecycle="suspended")]


def test_a_destroyed_event_on_an_active_target_still_records() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = "item.destroyed"

    created = _with(conn, named)
    assert created["event"] == "item.destroyed"
    assert created["to_lifecycle"] == "active"
    assert _rows(conn) == [_row(event="item.destroyed")]


def test_a_status_event_on_a_destroyed_target_still_records() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["event"] = "item.status_changed"

    created = _with(conn, named, to_lifecycle="destroyed")
    assert created["event"] == "item.status_changed"
    assert created["to_lifecycle"] == "destroyed"
    assert created["lifecycle"] == "destroyed"
    assert _rows(conn) == [
        _row(
            to_lifecycle="destroyed",
            event="item.status_changed",
            lifecycle="destroyed",
        )
    ]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "item_quarantine"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_record_kept_that_is_not_true_is_history_rewrite() -> None:
    for value in (False, 0, 1, None, "true"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["record_kept"] = planted

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_deleted_that_is_not_false_is_history_rewrite() -> None:
    for value in (True, 0, None, "false"):
        conn = _private()

        def named(result: dict[str, object], planted: object = value) -> None:
            result["deleted"] = planted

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
        INSERT INTO live_item_clear ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[7] = "item.destroyed"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_lifecycle_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[8] = "suspended"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_record_kept_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[9] = 0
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
    assert again["event"] == "item.status_changed"
    assert again["lifecycle"] == "active"
    assert again["record_kept"] is True
    assert again["deleted"] is False
    assert again["dispute_resolved"] is False
    assert again["actor_role"] == "registry"
    assert again["holds_sol"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_item_clear SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_item_clear")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
