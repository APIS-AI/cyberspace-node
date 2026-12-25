"""A plugin subscribe result is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_plugin_subscribe_result as subscribe  # noqa: E402
import sprawl_live_plugin_subscribe_result as live  # noqa: E402


class _Text(str):
    pass


class _Map(dict):
    pass


def _row(
    *,
    signal: str = "room.on_message",
    scope: str = "room_id",
    filters_present: int = 0,
    at_least_once: int = 1,
    fidelity: str = "recover",
) -> tuple[object, ...]:
    return (
        "plugin_subscribe_result",
        signal,
        scope,
        filters_present,
        1,
        at_least_once,
        fidelity,
        "event_id",
        1,
        1,
    )


MESSAGE = _row()
LATEST = _row(
    signal="object.on_position_change",
    scope="object_id",
    at_least_once=0,
    fidelity="latest",
)
FILTERED = _row(
    signal="room.on_policy_change",
    filters_present=1,
)
OBJECT_SCOPE = _row(
    signal="room.on_message",
    scope="object_id",
)

_COLUMNS = """
    kind, signal, scope, filters_present, buffered, at_least_once,
    fidelity, correlated_by, accepted, readable
"""

_SIGNALS = (
    "room.on_join_request",
    "room.on_message",
    "room.on_policy_change",
    "room.on_join",
    "object.on_state_change",
    "object.on_position_change",
    "permission.on_revoked",
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-subscribe-result-")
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


def _message(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "signal": "room.on_message",
        "scope": {"room_id": "room-1"},
        "subscription_id": "sub-secret",
    }
    fields.update(overrides)
    return fields


def _position(**overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "signal": "object.on_position_change",
        "scope": {"object_id": "lamp-1"},
        "subscription_id": "sub-secret",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_subscribe_result(conn, **_message(**overrides))


def _save_latest(
    conn: sqlite3.Connection,
    **overrides: object,
) -> dict[str, object]:
    return live.store_plugin_subscribe_result(conn, **_position(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_subscribe_result
            ORDER BY signal, scope
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except subscribe.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    signal: str = "room.on_message",
    scope: str = "room_id",
    filters_present: bool = False,
    at_least_once: bool = True,
    fidelity: str = "recover",
) -> None:
    assert result["kind"] == "plugin_subscribe_result"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "subscription_id" not in result
    assert "filters" not in result
    assert "subscribes" not in result
    assert result["joins"] is False
    assert result["subscribed"] is False
    assert result["issued"] is False
    assert result["filters_present"] is filters_present
    assert result["filters_applied"] is False
    assert result["filters_read"] is False
    assert result["signal"] == signal
    assert type(result["signal"]) is str
    assert result["scope"] == scope
    assert type(result["scope"]) is str
    assert result["rewritten"] is False
    assert result["buffered"] is True
    assert result["at_least_once"] is at_least_once
    assert result["fidelity"] == fidelity
    assert type(result["fidelity"]) is str
    assert result["correlated_by"] == "event_id"
    assert type(result["correlated_by"]) is str
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "sub-secret" not in rendered
    assert "sub-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "sub-secret" not in dumped
    assert "sub-unstored" not in dumped
    assert "subscription_id" not in dumped
    assert "stored" not in dumped
    assert "joins" not in dumped
    assert "subscribed" not in dumped
    assert "issued" not in dumped
    assert "filters_applied" not in dumped
    assert "filters_read" not in dumped
    assert "rewritten" not in dumped
    assert "subscribes" not in dumped
    assert "issues" not in dumped
    assert "rewrites" not in dumped
    assert "applies_filters" not in dumped
    assert "read_by_client" not in dumped
    assert "correlates_by_event_id" not in dumped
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
    original = live.check_plugin_subscribe_result

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_subscribe_result = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_subscribe_result = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_subscribe_result

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_subscribe_result = wrapped
    try:
        try:
            save(conn)
        except subscribe.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_subscribe_result = original


def test_a_subscribe_result_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [MESSAGE]
    assert _tables(conn) == ["live_plugin_subscribe_result"]
    _stays_off(_dump(conn))


def test_the_same_pair_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, joins=False, subscribes=False)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_another_scope_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(conn, scope={"object_id": "lamp-1"})
    _reading(other, scope="object_id")
    assert _rows(conn) == [OBJECT_SCOPE, MESSAGE]
    _stays_off(_dump(conn))


def test_another_signal_is_another_row() -> None:
    conn = _private()
    _save(conn)
    latest = _save_latest(conn)
    _reading(
        latest,
        signal="object.on_position_change",
        scope="object_id",
        at_least_once=False,
        fidelity="latest",
    )
    assert _rows(conn) == [LATEST, MESSAGE]
    _stays_off(_dump(conn))


def test_an_omitted_filters_is_not_present() -> None:
    conn = _private()
    created = live.store_plugin_subscribe_result(
        conn,
        signal="room.on_message",
        scope={"room_id": "room-1"},
        subscription_id="sub-secret",
    )
    _reading(created, filters_present=False)
    assert "filters" not in created
    assert _rows(conn) == [MESSAGE]


def test_an_empty_filter_dict_is_present() -> None:
    conn = _private()
    created = _save(
        conn,
        signal="room.on_policy_change",
        filters={},
    )
    _reading(
        created,
        signal="room.on_policy_change",
        filters_present=True,
    )
    assert _rows(conn) == [FILTERED]
    _stays_off(_dump(conn))


def test_a_filter_value_stays_off_the_row() -> None:
    conn = _private()
    created = _save(
        conn,
        signal="plugin.on_disable",
        scope={"plugin_id": "sub-secret"},
        filters={"note": "sub-secret"},
    )
    _reading(
        created,
        signal="plugin.on_disable",
        scope="plugin_id",
        filters_present=True,
    )
    assert _rows(conn) == [
        _row(signal="plugin.on_disable", scope="plugin_id", filters_present=1),
    ]
    _stays_off(_dump(conn))


def test_a_named_scope_value_stays_off_the_row() -> None:
    conn = _private()
    created = _save(conn, scope={"room_id": "sub-secret"})
    _reading(created)
    assert _rows(conn) == [MESSAGE]
    _stays_off(_dump(conn))


def test_every_scope_key_is_its_own_row() -> None:
    conn = _private()
    signal = "room.on_join"
    for scope, named in (
        ("room_id", "room-1"),
        ("object_id", "lamp-1"),
        ("node_id", "node-1"),
        ("plugin_id", "plugin-1"),
    ):
        created = _save(conn, signal=signal, scope={scope: named})
        _reading(created, signal=signal, scope=scope)
    assert _rows(conn) == [
        _row(signal=signal, scope="node_id"),
        _row(signal=signal, scope="object_id"),
        _row(signal=signal, scope="plugin_id"),
        _row(signal=signal, scope="room_id"),
    ]


def test_every_signal_records_its_delivery() -> None:
    conn = _private()
    for signal in _SIGNALS:
        created = _save(conn, signal=signal, scope={"room_id": "room-1"})
        latest = signal == "object.on_position_change"
        _reading(
            created,
            signal=signal,
            at_least_once=not latest,
            fidelity="latest" if latest else "recover",
        )
    assert len(_rows(conn)) == len(_SIGNALS)
    _stays_off(_dump(conn))


def test_an_explicit_recover_bit_is_the_same_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn, at_least_once=True)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_an_explicit_latest_bit_is_the_same_row() -> None:
    conn = _private()
    _save_latest(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save_latest(conn, at_least_once=False)
    _reading(
        again,
        signal="object.on_position_change",
        scope="object_id",
        at_least_once=False,
        fidelity="latest",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_the_check_defaults_still_record_the_row() -> None:
    conn = _private()
    created = live.store_plugin_subscribe_result(
        conn,
        signal="room.on_message",
        scope={"room_id": "room-1"},
        subscription_id="sub-secret",
    )
    _reading(created)
    assert created["buffered"] is True
    assert created["correlated_by"] == "event_id"
    assert "subscribes" not in created
    assert _rows(conn) == [MESSAGE]


def test_a_signal_outside_the_set_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "bad_signal", signal="", scope={})
    _refuses(conn, "bad_signal", signal="room.say")
    _refuses(conn, "bad_signal", signal=_Text("room.on_message"))


def test_a_scope_that_is_not_one_key_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_scope", scope={})
    _refuses(conn, "bad_scope", scope={"room_id": "room-1", "object_id": "lamp-1"})
    _refuses(conn, "bad_scope", scope={"user_id": "room-1"})
    _refuses(conn, "bad_scope", scope={"room_id": ""})
    _refuses(conn, "bad_scope", scope={"room_id": _Text("room-1")})
    _refuses(conn, "bad_scope", scope=_Map({"room_id": "room-1"}))
    _refuses(conn, "bad_scope", scope="room_id")


def test_a_missing_subscription_id_is_checked_before_filters() -> None:
    conn = _private()
    _refuses(conn, "subscription_id_missing", subscription_id="", filters=None)
    _refuses(conn, "subscription_id_missing", subscription_id=_Text("sub-secret"))


def test_none_is_malformed_filters_and_not_the_omit() -> None:
    conn = _private()
    _refuses(conn, "malformed_filters", filters=None)
    _refuses(conn, "malformed_filters", filters=_Map({"note": "sub-secret"}))
    _refuses(conn, "malformed_filters", filters="sub-secret")
    _refuses(conn, "malformed_filters", filters=[])


def test_delivery_flags_are_checked_in_order() -> None:
    conn = _private()
    _refuses(conn, "buffered", buffered="yes", correlates_by_event_id=False)
    _refuses(conn, "not_buffered", buffered=False)
    _refuses(conn, "correlates_by_event_id", correlates_by_event_id="yes")
    _refuses(conn, "event_id", correlates_by_event_id=False)
    _refuses(conn, "at_least_once", at_least_once="yes")
    _refuses(conn, "not_at_least_once", at_least_once=False)
    _refuses(
        conn,
        "folded",
        signal="object.on_position_change",
        scope={"object_id": "lamp-1"},
        at_least_once=True,
    )
    _refuses(
        conn,
        "at_least_once",
        signal="object.on_position_change",
        scope={"object_id": "lamp-1"},
        at_least_once="yes",
        subscribes=True,
    )


def test_a_flag_that_is_not_a_bool_is_checked_before_its_refusal() -> None:
    conn = _private()
    _refuses(conn, "applies_filters", applies_filters="yes", subscribes=True)
    _refuses(conn, "filters_not_applied", applies_filters=True)
    _refuses(conn, "read_by_client", read_by_client="yes")
    _refuses(conn, "filters_not_read", read_by_client=True)
    _refuses(conn, "subscribes", subscribes="yes")
    _refuses(conn, "does_not_subscribe", subscribes=True)
    _refuses(conn, "issues", issues="yes")
    _refuses(conn, "does_not_issue", issues=True)
    _refuses(conn, "rewrites", rewrites="yes")
    _refuses(conn, "not_rewritten", rewrites=True)
    _refuses(conn, "joins", joins="yes", holds_sol=True)
    _refuses(conn, "does_not_join", joins=True)
    _refuses(conn, "holds_sol", holds_sol="yes")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance="yes")
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol="yes")
    _refuses(conn, "routes_sol", routes_sol=True)


def test_a_missing_signal_or_scope_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("signal"))
    _mutate(conn, lambda result: result.__setitem__("signal", ""))
    _mutate(conn, lambda result: result.__setitem__("signal", "room.say"))
    _mutate(conn, lambda result: result.__setitem__("signal", _Text("room.on_message")))
    _mutate(conn, lambda result: result.pop("scope"))
    _mutate(conn, lambda result: result.__setitem__("scope", ""))
    _mutate(conn, lambda result: result.__setitem__("scope", "user_id"))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("room_id")))
    assert _tables(conn) == []


def test_a_scope_key_subclass_is_history_rewrite() -> None:
    conn = _private()
    try:
        _save(conn, scope={_Text("room_id"): "room-1"})
    except subscribe.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _tables(conn) == []


def test_a_filters_bit_that_is_not_the_call_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("filters_present", True))
    _mutate(conn, lambda result: result.__setitem__("filters_present", 1))
    _mutate(conn, lambda result: result.__setitem__("filters_present", _Text("no")))

    def save_filtered(conn: sqlite3.Connection) -> dict[str, object]:
        return _save(conn, signal="room.on_policy_change", filters={})

    _mutate(
        conn,
        lambda result: result.__setitem__("filters_present", False),
        save_filtered,
    )
    assert _tables(conn) == []


def test_a_missing_filters_bit_records_whether_a_dict_was_passed() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("filters_present")

    created = _with(conn, dropped)
    assert "filters_present" not in created
    assert _rows(conn) == [MESSAGE]
    other = _private()

    def save_filtered(target: sqlite3.Connection) -> dict[str, object]:
        return _save(target, signal="room.on_policy_change", filters={"note": "sub-secret"})

    created = _with(other, dropped, save_filtered)
    assert "filters_present" not in created
    assert _rows(other) == [FILTERED]
    _stays_off(_dump(other))


def test_a_buffered_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("buffered", False))
    _mutate(conn, lambda result: result.__setitem__("buffered", 1))
    assert _tables(conn) == []


def test_a_missing_buffered_bit_records_true() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("buffered"))
    assert "buffered" not in created
    assert _rows(conn) == [MESSAGE]


def test_an_at_least_once_bit_that_does_not_match_the_signal_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("at_least_once", False))
    _mutate(conn, lambda result: result.__setitem__("at_least_once", 1))
    _mutate(
        conn,
        lambda result: result.__setitem__("at_least_once", True),
        _save_latest,
    )
    assert _tables(conn) == []


def test_a_missing_at_least_once_bit_follows_the_signal() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("at_least_once")

    created = _with(conn, dropped)
    assert "at_least_once" not in created
    assert _rows(conn) == [MESSAGE]
    other = _private()
    created = _with(other, dropped, _save_latest)
    assert "at_least_once" not in created
    assert _rows(other) == [LATEST]


def test_a_fidelity_that_does_not_match_the_signal_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("fidelity", "latest"))
    _mutate(conn, lambda result: result.__setitem__("fidelity", _Text("recover")))
    _mutate(conn, lambda result: result.__setitem__("fidelity", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("fidelity", "recover"),
        _save_latest,
    )
    _mutate(
        conn,
        lambda result: result.__setitem__("fidelity", _Text("latest")),
        _save_latest,
    )
    assert _tables(conn) == []


def test_a_missing_fidelity_follows_the_signal() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("fidelity")

    created = _with(conn, dropped)
    assert "fidelity" not in created
    assert _rows(conn) == [MESSAGE]
    other = _private()
    created = _with(other, dropped, _save_latest)
    assert "fidelity" not in created
    assert _rows(other) == [LATEST]


def test_a_correlated_by_that_is_not_event_id_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("correlated_by", "message_id"))
    _mutate(conn, lambda result: result.__setitem__("correlated_by", _Text("event_id")))
    _mutate(conn, lambda result: result.__setitem__("correlated_by", ""))
    assert _tables(conn) == []


def test_a_missing_correlated_by_records_event_id() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("correlated_by"))
    assert "correlated_by" not in created
    assert _rows(conn) == [MESSAGE]


def test_a_kind_that_is_not_plugin_subscribe_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_permissions"))
    assert _tables(conn) == []


def test_a_missing_kind_records_plugin_subscribe_result() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [MESSAGE]


def test_a_kind_subclass_of_plugin_subscribe_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_subscribe_result")),
    )
    assert _tables(conn) == []


def test_a_kind_subclass_of_another_word_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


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
    assert _rows(conn) == [MESSAGE]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("sub-unstored")

    created = _with(conn, named)
    assert created["stored"] == "sub-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("subscribed", True))
    _mutate(conn, lambda result: result.__setitem__("issued", True))
    _mutate(conn, lambda result: result.__setitem__("subscription_id", "sub-secret"))
    _mutate(conn, lambda result: result.__setitem__("filters", {"note": "sub-secret"}))
    _mutate(conn, lambda result: result.__setitem__("subscribes", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("sub-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []
    assert "sub-secret" not in _dump(conn)


def test_a_false_subscription_id_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["subscription_id"] = False
        result["filters"] = False
        result["subscribes"] = False

    created = _with(conn, marked)
    assert created["subscription_id"] is False
    assert created["filters"] is False
    assert created["kind"] == "plugin_subscribe_result"
    assert _rows(conn) == [MESSAGE]
    _stays_off(_dump(conn))


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["subscribed"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["subscribed"] is False
    assert created["fee"] is False
    assert _rows(conn) == [MESSAGE]
    _stays_off(_dump(conn))


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    assert _tables(conn) == []


def test_a_different_filters_bit_for_the_same_pair_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    try:
        _save(conn, filters={})
    except subscribe.ObservationError as exc:
        assert exc.code == "history_rewrite"
    else:
        raise AssertionError("history_rewrite")
    assert _dump(conn) == before
    assert _rows(conn) == [MESSAGE]


def test_a_different_fidelity_for_the_same_pair_leaves_the_row() -> None:
    conn = _private()
    planted = list(MESSAGE)
    planted[6] = "latest"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_subscribe_result ({_COLUMNS})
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
        INSERT INTO live_plugin_subscribe_result ({_COLUMNS})
        VALUES ({', '.join('?' for _ in MESSAGE)})
        """,
        MESSAGE,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_at_least_once_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(MESSAGE)
    planted[5] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_subscribe_result ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(MESSAGE)
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_subscribe_result ({_COLUMNS})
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
        conn.execute("UPDATE live_plugin_subscribe_result SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_subscribe_result")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
