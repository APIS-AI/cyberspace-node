"""An item destroy is stored only after the check accepts it."""

from __future__ import annotations

import inspect
import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_governance as governance  # noqa: E402
import sprawl_live_item_destroy as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    item_id: str = "item-1",
    actor_role: str = "owner",
    reason: str = "owner_request",
    lifecycle: str = "active",
    event: str = "item.destroyed",
    record_kept: int = 1,
) -> tuple[object, ...]:
    return (
        "item_destroy",
        item_id,
        actor_role,
        reason,
        lifecycle,
        event,
        record_kept,
        1,
        1,
    )


ON = _row()

_COLUMNS = """
    kind, item_id, actor_role, reason, lifecycle, event, record_kept, accepted,
    readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "item_id": "item-1",
        "actor_role": "owner",
        "reason": "owner_request",
        "lifecycle": "active",
    }
    fields.update(overrides)
    return live.store_item_destroy(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_item_destroy'
        """
    ).fetchone()
    if found is None:
        return []
    found_rows = [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_item_destroy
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
    original = live.check_item_destroy

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_destroy = wrapped
    try:
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_item_destroy = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_item_destroy

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_item_destroy = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_item_destroy = original


def _names(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_item_destroy)")
    ]


def test_a_destroy_keeps_the_record_readable() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "item_destroy"
    assert created["item_id"] == "item-1"
    assert created["actor_role"] == "owner"
    assert created["reason"] == "owner_request"
    assert created["lifecycle"] == "active"
    assert created["event"] == "item.destroyed"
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
        "actor_role",
        "reason",
        "lifecycle",
        "event",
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
    assert _tables(conn) == ["live_item_destroy"]
    source = inspect.getsource(live)
    assert "store_item_clear(" not in source
    assert "import sprawl_live_item_clear" not in source
    assert "check_item_clear(" not in source
    assert "check_item_quarantine(" not in source
    assert "check_item_event(" not in source
    assert "import sprawl_live_item_governance" not in source
    assert "ObservationError" not in source
    assert "sprawl_node_runtime" not in source


def test_a_different_key_is_another_row() -> None:
    conn = _private()
    _save(conn)
    _save(conn, item_id="item-3")
    _save(conn, actor_role="node_operator", reason="crafting")
    _save(conn, reason="bridge_burn")
    _save(conn, lifecycle="suspended")
    assert _rows(conn) == sorted(
        [
            ON,
            _row(item_id="item-3"),
            _row(actor_role="node_operator", reason="crafting"),
            _row(reason="bridge_burn"),
            _row(lifecycle="suspended"),
        ]
    )


def test_crafting_and_bridge_burn_accept_each_role() -> None:
    conn = _private()
    for reason in ("crafting", "bridge_burn"):
        for actor in ("owner", "node_operator", "registry"):
            created = _save(conn, actor_role=actor, reason=reason)
            assert created["actor_role"] == actor
            assert created["reason"] == reason
            assert created["event"] == "item.destroyed"
            assert created["lifecycle"] == "active"
            assert created["record_kept"] is True
            assert created["deleted"] is False
    assert len(_rows(conn)) == 6


def test_a_quarantine_void_is_accepted_for_the_quarantine_actors() -> None:
    conn = _private()
    for actor in ("node_operator", "registry"):
        created = _save(
            conn,
            actor_role=actor,
            reason="quarantine_void",
            lifecycle="quarantined",
        )
        assert created["actor_role"] == actor
        assert created["reason"] == "quarantine_void"
        assert created["lifecycle"] == "quarantined"
        assert created["event"] == "item.destroyed"
        assert created["record_kept"] is True
    assert _rows(conn) == sorted(
        [
            _row(
                actor_role="node_operator",
                reason="quarantine_void",
                lifecycle="quarantined",
            ),
            _row(
                actor_role="registry",
                reason="quarantine_void",
                lifecycle="quarantined",
            ),
        ]
    )


def test_a_whitespace_item_id_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, item_id=" ")
    assert created["item_id"] == " "
    assert created["event"] == "item.destroyed"
    assert created["lifecycle"] == "active"
    assert _rows(conn) == [_row(item_id=" ")]


def test_a_whitespace_lifecycle_is_its_own_row() -> None:
    conn = _private()
    created = _save(conn, lifecycle=" ")
    assert created["lifecycle"] == " "
    assert created["reason"] == "owner_request"
    assert created["event"] == "item.destroyed"
    assert _rows(conn) == [_row(lifecycle=" ")]


def test_a_whitespace_actor_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = " "

    created = _with(conn, named)
    assert created["actor_role"] == " "
    assert _rows(conn) == sorted([ON, _row(actor_role=" ")])


def test_a_whitespace_reason_on_the_return_is_its_own_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["reason"] = " "

    created = _with(conn, named)
    assert created["reason"] == " "
    assert _rows(conn) == sorted([ON, _row(reason=" ")])


def test_a_reason_outside_the_set_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["reason"] = "other"

    created = _with(conn, named)
    assert created["reason"] == "other"
    assert _rows(conn) == sorted([ON, _row(reason="other")])


def test_a_role_outside_the_set_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = "guest"

    created = _with(conn, named)
    assert created["actor_role"] == "guest"
    assert _rows(conn) == sorted([ON, _row(actor_role="guest")])


def test_an_owner_request_by_another_role_on_the_return_is_another_row() -> None:
    conn = _private()
    _save(conn)

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = "node_operator"

    created = _with(conn, named)
    assert created["reason"] == "owner_request"
    assert created["actor_role"] == "node_operator"
    assert _rows(conn) == sorted(
        [ON, _row(actor_role="node_operator")]
    )


def test_a_quarantine_void_lifecycle_on_the_return_is_another_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["lifecycle"] = "active"

    created = _with(
        conn,
        named,
        actor_role="node_operator",
        reason="quarantine_void",
        lifecycle="quarantined",
    )
    assert created["reason"] == "quarantine_void"
    assert created["lifecycle"] == "active"
    assert _rows(conn) == [
        _row(
            actor_role="node_operator",
            reason="quarantine_void",
            lifecycle="active",
        )
    ]


def test_a_quarantine_void_actor_on_the_return_is_another_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["actor_role"] = "owner"

    created = _with(
        conn,
        named,
        actor_role="node_operator",
        reason="quarantine_void",
        lifecycle="quarantined",
    )
    assert created["actor_role"] == "owner"
    assert created["reason"] == "quarantine_void"
    assert _rows(conn) == [
        _row(
            actor_role="owner",
            reason="quarantine_void",
            lifecycle="quarantined",
        )
    ]


def test_refusals_do_not_write() -> None:
    cases = (
        ({"item_id": ""}, "id_missing"),
        ({"item_id": None}, "id_missing"),
        ({"item_id": _Text("item-1")}, "id_missing"),
        ({"item_id": _Text("destroy-secret")}, "id_missing"),
        ({"reason": ""}, "bad_reason"),
        ({"reason": None}, "bad_reason"),
        ({"reason": _Text("owner_request")}, "bad_reason"),
        ({"reason": " "}, "bad_reason"),
        ({"reason": "other"}, "bad_reason"),
        ({"reason": 1}, "bad_reason"),
        ({"reason": True}, "bad_reason"),
        ({"actor_role": ""}, "destroy_denied"),
        ({"actor_role": None}, "destroy_denied"),
        ({"actor_role": _Text("owner")}, "destroy_denied"),
        ({"actor_role": " "}, "destroy_denied"),
        ({"actor_role": "guest"}, "destroy_denied"),
        ({"actor_role": 1}, "destroy_denied"),
        ({"actor_role": True}, "destroy_denied"),
        ({"actor_role": "node_operator"}, "destroy_denied"),
        ({"actor_role": "registry"}, "destroy_denied"),
        (
            {
                "actor_role": "owner",
                "reason": "quarantine_void",
                "lifecycle": "quarantined",
            },
            "destroy_denied",
        ),
        (
            {
                "actor_role": "node_operator",
                "reason": "quarantine_void",
                "lifecycle": "",
            },
            "destroy_denied",
        ),
        (
            {
                "actor_role": "node_operator",
                "reason": "quarantine_void",
                "lifecycle": " ",
            },
            "destroy_denied",
        ),
        (
            {
                "actor_role": "node_operator",
                "reason": "quarantine_void",
                "lifecycle": None,
            },
            "destroy_denied",
        ),
        (
            {
                "actor_role": "node_operator",
                "reason": "quarantine_void",
                "lifecycle": "active",
            },
            "destroy_denied",
        ),
        (
            {
                "actor_role": "node_operator",
                "reason": "quarantine_void",
                "lifecycle": "suspended",
            },
            "destroy_denied",
        ),
        (
            {
                "actor_role": "node_operator",
                "reason": "quarantine_void",
                "lifecycle": "destroyed",
            },
            "destroy_denied",
        ),
        (
            {
                "actor_role": "guest",
                "reason": "quarantine_void",
                "lifecycle": "quarantined",
            },
            "destroy_denied",
        ),
    )
    for overrides, code in cases:
        conn = _private()
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
        assert _tables(conn) == []
        assert "destroy-secret" not in repr(_rows(conn))


def test_a_string_subclass_lifecycle_writes_nothing() -> None:
    cases = (
        {
            "lifecycle": _Text("active"),
        },
        {
            "actor_role": "node_operator",
            "reason": "quarantine_void",
            "lifecycle": _Text("quarantined"),
        },
        {
            "actor_role": "registry",
            "reason": "crafting",
            "lifecycle": _Text("active"),
        },
    )
    for overrides in cases:
        conn = _private()
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
        assert _tables(conn) == []


def test_an_empty_lifecycle_on_the_return_is_history_rewrite() -> None:
    for overrides in (
        {"lifecycle": ""},
        {"reason": "crafting", "lifecycle": ""},
        {"reason": "bridge_burn", "actor_role": "registry", "lifecycle": ""},
    ):
        conn = _private()
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
        assert caught.value.code != "bad_lifecycle"
        assert _tables(conn) == []


def test_a_lifecycle_whose_type_is_not_str_is_history_rewrite() -> None:
    for planted in (None, 1, True, False):
        conn = _private()
        with pytest.raises(governance.ItemGovernanceError) as caught:
            _save(conn, lifecycle=planted)
        assert caught.value.code == "history_rewrite"
        assert _tables(conn) == []


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(governance.ItemGovernanceError) as caught:
        live.store_item_destroy(
            None,
            item_id="item-1",
            actor_role="owner",
            reason="owner_request",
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


def test_a_missing_record_kept_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["record_kept"]

    created = _with(conn, named)
    assert "record_kept" not in created
    assert _rows(conn) == [ON]


def test_a_missing_event_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["event"]

    created = _with(conn, named)
    assert "event" not in created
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
    for field in ("item_id", "actor_role", "reason", "lifecycle"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            del result[chosen]

        _mutate(conn, named)
        assert _tables(conn) == []


def test_an_empty_id_on_the_return_is_history_rewrite() -> None:
    for field in ("item_id", "actor_role", "reason", "lifecycle"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = ""

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_string_subclass_on_the_return_is_history_rewrite() -> None:
    for field in ("item_id", "actor_role", "reason", "lifecycle", "kind", "event"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = field) -> None:
            result[chosen] = _Text(str(result[chosen]))

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_text_whose_type_is_not_str_is_history_rewrite() -> None:
    for field in ("item_id", "actor_role", "reason", "lifecycle", "event"):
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
    for event in ("item.status_changed", "", " ", "item.other"):
        conn = _private()

        def named(result: dict[str, object], chosen: str = event) -> None:
            result["event"] = chosen

        _mutate(conn, named)
        assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "item_clear"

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
        INSERT INTO live_item_destroy ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_event_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[5] = "item.status_changed"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_record_kept_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ON)
    planted[6] = 0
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
    assert again["event"] == "item.destroyed"
    assert again["lifecycle"] == "active"
    assert again["record_kept"] is True
    assert again["deleted"] is False
    assert again["actor_role"] == "owner"
    assert again["reason"] == "owner_request"
    assert again["holds_sol"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [ON]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_item_destroy SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_item_destroy")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
