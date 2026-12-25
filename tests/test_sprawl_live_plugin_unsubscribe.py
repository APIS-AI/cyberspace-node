"""A plugin unsubscribe is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_unsubscribe as unsubscribe  # noqa: E402
import sprawl_live_plugin_unsubscribe as live  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    plugin_id: str = "bouncer",
    subscription_id: str = "sub-1",
    reason: str = "cleanup",
) -> tuple[object, ...]:
    return (
        "plugin_unsubscribe",
        plugin_id,
        subscription_id,
        reason,
        1,
        1,
        1,
    )


CLEANUP = _row()
PERMISSION = _row(subscription_id="sub-2", reason="permission_change")
DISABLE = _row(plugin_id="lamp", reason="disable")
QUIET = _row(plugin_id="door", subscription_id="sub-9")

_COLUMNS = """
    kind, plugin_id, subscription_id, reason, resident, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-unsubscribe-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
    ]


def _named(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "bouncer",
        "subscription_id": "sub-1",
        "resident": True,
        "reason": "cleanup",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_unsubscribe(conn, **_named(**overrides))


def _save_other(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields = _named(subscription_id="sub-2", reason="permission_change")
    fields.update(overrides)
    return live.store_plugin_unsubscribe(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_unsubscribe
            ORDER BY plugin_id, subscription_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except unsubscribe.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "bouncer",
    subscription_id: str = "sub-1",
    reason: str = "cleanup",
) -> None:
    assert result["kind"] == "plugin_unsubscribe"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "removes" not in result
    assert "stores" not in result
    assert result["joins"] is False
    assert result["removed"] is False
    assert result["resident"] is True
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["subscription_id"] == subscription_id
    assert type(result["subscription_id"]) is str
    assert result["reason"] == reason
    assert type(result["reason"]) is str
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "unsub-secret" not in rendered
    assert "unsub-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "unsub-secret" not in dumped
    assert "unsub-unstored" not in dumped
    assert "stored" not in dumped
    assert "removes" not in dumped
    assert "joins" not in dumped
    assert "removed" not in dumped
    assert "stores" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_unsubscribe

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_unsubscribe = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_unsubscribe = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_unsubscribe

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_unsubscribe = wrapped
    try:
        try:
            save(conn)
        except unsubscribe.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_unsubscribe = original


def test_an_unsubscribe_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [CLEANUP]
    assert _tables(conn) == ["live_plugin_unsubscribe"]
    _stays_off(_dump(conn))


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, removes=False, joins=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_subscription_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save_other(conn)
    _reading(other, subscription_id="sub-2", reason="permission_change")
    lamp = live.store_plugin_unsubscribe(
        conn,
        plugin_id="lamp",
        subscription_id="sub-1",
        resident=True,
        reason="disable",
    )
    _reading(lamp, plugin_id="lamp", reason="disable")
    quiet = live.store_plugin_unsubscribe(
        conn,
        plugin_id="door",
        subscription_id="sub-9",
        resident=True,
        reason="cleanup",
    )
    _reading(quiet, plugin_id="door", subscription_id="sub-9")
    assert _rows(conn) == [CLEANUP, PERMISSION, QUIET, DISABLE]
    _stays_off(_dump(conn))


def test_each_reason_is_a_row() -> None:
    conn = _private()
    for reason in ("cleanup", "permission_change", "disable"):
        created = live.store_plugin_unsubscribe(
            conn,
            plugin_id="bouncer",
            subscription_id=reason,
            resident=True,
            reason=reason,
        )
        _reading(created, subscription_id=reason, reason=reason)
    assert _rows(conn) == [
        _row(subscription_id="cleanup", reason="cleanup"),
        _row(subscription_id="disable", reason="disable"),
        _row(subscription_id="permission_change", reason="permission_change"),
    ]


def test_a_pair_the_check_accepts_is_not_stripped() -> None:
    conn = _private()
    created = live.store_plugin_unsubscribe(
        conn,
        plugin_id="plugin-2",
        subscription_id="sub_9",
        resident=True,
        reason="cleanup",
    )
    _reading(created, plugin_id="plugin-2", subscription_id="sub_9")
    assert _rows(conn) == [_row(plugin_id="plugin-2", subscription_id="sub_9")]


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_unsubscribe(
        conn,
        plugin_id="bouncer",
        subscription_id="sub-1",
        resident=True,
        reason="cleanup",
    )
    _reading(created)
    assert created["removed"] is False
    assert "removes" not in created
    assert "stores" not in created
    assert _rows(conn) == [CLEANUP]


def test_an_empty_plugin_id_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="")
    _refuses(conn, "plugin_id_missing", plugin_id=None)
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("bouncer"))
    _refuses(conn, "plugin_id_missing", plugin_id="", resident=False)
    _refuses(conn, "plugin_id_missing", plugin_id="", reason="")


def test_an_empty_subscription_id_is_next() -> None:
    conn = _private()
    _refuses(conn, "subscription_id_missing", subscription_id="")
    _refuses(conn, "subscription_id_missing", subscription_id=None)
    _refuses(conn, "subscription_id_missing", subscription_id=1)
    _refuses(
        conn,
        "subscription_id_missing",
        subscription_id=_Text("sub-1"),
        resident=False,
    )


def test_a_one_shot_session_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "resident", resident="yes", reason="")
    _refuses(conn, "resident", resident=None)
    _refuses(
        conn,
        "unsupported_op",
        plugin_id="unsub-secret",
        subscription_id="unsub-secret",
        resident=False,
        reason="",
    )
    _refuses(conn, "unsupported_op", resident=False, reason="quit")


def test_a_reason_outside_the_three_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_reason", reason="")
    _refuses(conn, "bad_reason", reason="quit")
    _refuses(conn, "bad_reason", reason=None)
    _refuses(conn, "bad_reason", reason=_Text("cleanup"))


def test_a_flag_that_is_not_a_bool_is_checked_before_its_refusal() -> None:
    conn = _private()
    _refuses(conn, "removes", removes="yes", joins=True)
    _refuses(conn, "does_not_remove", removes=True)
    _refuses(conn, "joins", joins="yes")
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "stores", stores="yes")
    _refuses(conn, "does_not_store", stores=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_or_bad_id_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("plugin_id"))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", ""))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", _Text("bouncer")))
    _mutate(conn, lambda result: result.pop("subscription_id"))
    _mutate(conn, lambda result: result.__setitem__("subscription_id", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("subscription_id", _Text("sub-1")),
    )
    assert _tables(conn) == []


def test_a_bad_reason_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("reason"))
    _mutate(conn, lambda result: result.__setitem__("reason", ""))
    _mutate(conn, lambda result: result.__setitem__("reason", "quit"))
    _mutate(conn, lambda result: result.__setitem__("reason", _Text("cleanup")))
    _mutate(conn, lambda result: result.__setitem__("reason", _Text("other")))
    assert _tables(conn) == []


def test_a_false_resident_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("resident", False))
    _mutate(conn, lambda result: result.__setitem__("resident", 1))
    _mutate(conn, lambda result: result.__setitem__("resident", "yes"))
    assert _tables(conn) == []


def test_a_missing_resident_bit_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("resident"))
    assert "resident" not in created
    assert _rows(conn) == [CLEANUP]


def test_a_kind_that_is_not_plugin_unsubscribe_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_signal_naming"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_unsubscribe_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_unsubscribe")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_kind_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [CLEANUP]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    assert _tables(conn) == []


def test_a_readable_bit_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", 1))
    assert _tables(conn) == []


def test_a_missing_readable_bit_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [CLEANUP]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("unsub-unstored")

    created = _with(conn, named)
    assert created["stored"] == "unsub-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("removed", True))
    _mutate(conn, lambda result: result.__setitem__("removes", True))
    _mutate(conn, lambda result: result.__setitem__("stores", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("unsub-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["removes"] = False
        result["stores"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["removes"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_unsubscribe"
    assert _rows(conn) == [CLEANUP]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("joins")
        result.pop("removed")
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")

    created = _with(conn, dropped)
    assert "joins" not in created
    assert "removed" not in created
    assert "stored" not in created
    assert _rows(conn) == [CLEANUP]


def test_a_present_accepted_bit_that_is_true_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("accepted", True))
    assert created["accepted"] is True
    assert _rows(conn) == [CLEANUP]


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", 1))
    assert _tables(conn) == []


def test_a_different_reason_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        _save(conn, reason="disable")
    except unsubscribe.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [CLEANUP]


def test_a_planted_resident_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(CLEANUP)
    planted[4] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_unsubscribe ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_reason_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(CLEANUP)
    planted[3] = "disable"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_unsubscribe ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_same_planted_key_does_not_write_again() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_unsubscribe ({_COLUMNS})
        VALUES ({', '.join('?' for _ in CLEANUP)})
        """,
        CLEANUP,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(CLEANUP)
    planted[5] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_unsubscribe ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_plugin_unsubscribe SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_unsubscribe")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_unsubscribe(conn, "bouncer")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
