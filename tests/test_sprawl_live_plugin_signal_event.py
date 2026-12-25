"""A plugin signal event is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_signal_event as live  # noqa: E402
import sprawl_plugin_signal_event as signal_event  # noqa: E402


class _Text(str):
    pass


class _Map(dict):
    pass


def _row(
    *,
    plugin_id: str = "bouncer",
    subscription_id: str = "sub-1",
    signal: str = "room.on_join_request",
    scope_key: str = "room_id",
) -> tuple[object, ...]:
    return (
        "plugin_signal_event",
        plugin_id,
        subscription_id,
        signal,
        scope_key,
        1,
        1,
        0,
        0,
        1,
        1,
    )


JOIN = _row()
MESSAGE = _row(signal="room.on_message")
OBJECT = _row(signal="object.on_state_change", scope_key="object_id")
NODE = _row(signal="permission.on_revoked", scope_key="node_id")
PLUGIN = _row(
    plugin_id="lamp",
    subscription_id="sub-2",
    signal="plugin.on_disable",
    scope_key="plugin_id",
)
QUIET = _row(
    plugin_id="door",
    subscription_id="sub-9",
    signal="plugin.on_sandbox_warning",
    scope_key="plugin_id",
)

_COLUMNS = """
    kind, plugin_id, subscription_id, signal, scope_key, subscribed,
    permitted, delivers, payload_kept, accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-signal-event-")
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
        "signal": "room.on_join_request",
        "scope": {"room_id": "event-secret"},
        "payload": {"join_request_id": "event-unstored"},
        "subscribed": True,
        "permitted": True,
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_signal_event(conn, **_named(**overrides))


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_signal_event
            ORDER BY plugin_id, subscription_id, signal, scope_key
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except signal_event.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    plugin_id: str = "bouncer",
    subscription_id: str = "sub-1",
    signal: str = "room.on_join_request",
    scope_key: str = "room_id",
) -> None:
    assert result["kind"] == "plugin_signal_event"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert "keeps_payload" not in result
    assert "stores" not in result
    assert result["joins"] is False
    assert result["delivers"] is False
    assert result["payload_kept"] is False
    assert result["subscribed"] is True
    assert result["permitted"] is True
    assert result["plugin_id"] == plugin_id
    assert type(result["plugin_id"]) is str
    assert result["subscription_id"] == subscription_id
    assert type(result["subscription_id"]) is str
    assert result["signal"] == signal
    assert type(result["signal"]) is str
    assert result["scope_key"] == scope_key
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    rendered = repr(result)
    assert "event-secret" not in rendered
    assert "event-unstored" not in rendered


def _stays_off(dumped: str) -> None:
    assert "event-secret" not in dumped
    assert "event-unstored" not in dumped
    assert "keeps_payload" not in dumped
    assert "joins" not in dumped
    assert "stores" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee INTEGER" not in dumped
    assert ", fee " not in dumped


def _with(
    conn: sqlite3.Connection,
    change,
    save=_save,
) -> dict[str, object]:
    original = live.check_plugin_signal_event

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_signal_event = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_signal_event = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_signal_event

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_signal_event = wrapped
    try:
        try:
            save(conn)
        except signal_event.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_signal_event = original


def test_a_signal_event_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert type(created["scope_key"]) is str
    assert _rows(conn) == [JOIN]
    assert _tables(conn) == ["live_plugin_signal_event"]
    _stays_off(_dump(conn))


def test_the_same_four_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        scope={"room_id": "other-room"},
        payload={"note": "event-unstored"},
    )
    _reading(again)
    assert "other-room" not in _dump(conn)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _stays_off(_dump(conn))


def test_another_plugin_subscription_signal_and_scope_are_other_rows() -> None:
    conn = _private()
    _save(conn)
    message = _save(conn, signal="room.on_message")
    _reading(message, signal="room.on_message")
    object_row = _save(
        conn,
        signal="object.on_state_change",
        scope={"object_id": "event-secret"},
    )
    _reading(
        object_row,
        signal="object.on_state_change",
        scope_key="object_id",
    )
    node_row = _save(
        conn,
        signal="permission.on_revoked",
        scope={"node_id": "event-secret"},
    )
    _reading(node_row, signal="permission.on_revoked", scope_key="node_id")
    plugin_row = _save(
        conn,
        plugin_id="lamp",
        subscription_id="sub-2",
        signal="plugin.on_disable",
        scope={"plugin_id": "event-secret"},
    )
    _reading(
        plugin_row,
        plugin_id="lamp",
        subscription_id="sub-2",
        signal="plugin.on_disable",
        scope_key="plugin_id",
    )
    quiet = live.store_plugin_signal_event(
        conn,
        plugin_id="door",
        subscription_id="sub-9",
        signal="plugin.on_sandbox_warning",
        scope={"plugin_id": "event-secret"},
        payload={},
        subscribed=True,
        permitted=True,
    )
    _reading(
        quiet,
        plugin_id="door",
        subscription_id="sub-9",
        signal="plugin.on_sandbox_warning",
        scope_key="plugin_id",
    )
    assert quiet["payload_kept"] is False
    assert _rows(conn) == [OBJECT, NODE, JOIN, MESSAGE, QUIET, PLUGIN]
    _stays_off(_dump(conn))


def test_an_empty_payload_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, payload={})
    _reading(created)
    assert created["payload_kept"] is False
    assert _rows(conn) == [JOIN]
    _stays_off(_dump(conn))


def test_a_scope_key_subclass_records_the_plain_key() -> None:
    conn = _private()
    created = _save(conn, scope={_Text("object_id"): "event-secret"})
    assert created["scope_key"] == "object_id"
    assert type(created["scope_key"]) is not str
    assert _rows(conn) == [_row(scope_key="object_id")]
    _stays_off(_dump(conn))


def test_the_plugin_id_is_checked_first() -> None:
    conn = _private()
    _refuses(conn, "plugin_id_missing", plugin_id="", subscription_id="")
    _refuses(conn, "plugin_id_missing", plugin_id=None)
    _refuses(conn, "plugin_id_missing", plugin_id=_Text("bouncer"))
    _refuses(conn, "subscription_id_missing", subscription_id="")
    _refuses(conn, "subscription_id_missing", subscription_id=None)
    _refuses(conn, "subscription_id_missing", subscription_id=_Text("sub-1"))


def test_a_bad_signal_is_checked_before_the_scope() -> None:
    conn = _private()
    _refuses(conn, "bad_signal", signal="", scope={})
    _refuses(conn, "bad_signal", signal=None, scope="nope")
    _refuses(conn, "bad_signal", signal=_Text("room.on_join_request"), scope={})
    _refuses(conn, "bad_signal", signal="resident.wake")
    _refuses(conn, "bad_signal", signal="balance.changed")


def test_a_bad_scope_is_checked_before_the_payload() -> None:
    conn = _private()
    _refuses(conn, "bad_scope", scope={}, payload="body")
    _refuses(conn, "bad_scope", scope=None)
    _refuses(conn, "bad_scope", scope=_Map({"room_id": "event-secret"}))
    _refuses(conn, "bad_scope", scope={"room_id": ""})
    _refuses(conn, "bad_scope", scope={"room_id": _Text("event-secret")})
    _refuses(conn, "bad_scope", scope={_Text("fee"): "event-secret"})
    _refuses(conn, "bad_scope", scope={"fee": "event-secret"})
    _refuses(
        conn,
        "bad_scope",
        scope={"room_id": "event-secret", "object_id": "event-secret"},
    )


def test_the_payload_and_the_claims_are_checked_next() -> None:
    conn = _private()
    _refuses(conn, "bad_payload", payload=None)
    _refuses(conn, "bad_payload", payload=_Map())
    _refuses(conn, "bad_payload", payload="body")
    _refuses(conn, "bad_payload", payload=[])
    _refuses(conn, "subscribed", subscribed="yes", permitted=False)
    _refuses(conn, "not_subscribed", subscribed=False)
    _refuses(conn, "permitted", permitted="yes")
    _refuses(conn, "not_permitted", permitted=False)
    _refuses(conn, "delivers", delivers="yes", keeps_payload=True)
    _refuses(conn, "does_not_deliver", delivers=True)
    _refuses(conn, "keeps_payload", keeps_payload="yes")
    _refuses(conn, "does_not_keep", keeps_payload=True)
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


def test_a_missing_or_bad_plugin_id_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("plugin_id"))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", ""))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", _Text("bouncer")))
    _mutate(conn, lambda result: result.__setitem__("plugin_id", 1))
    assert _tables(conn) == []


def test_a_missing_or_bad_subscription_id_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("subscription_id"))
    _mutate(conn, lambda result: result.__setitem__("subscription_id", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("subscription_id", _Text("sub-1")),
    )
    assert _tables(conn) == []


def test_a_bad_signal_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("signal"))
    _mutate(conn, lambda result: result.__setitem__("signal", ""))
    _mutate(
        conn,
        lambda result: result.__setitem__("signal", _Text("room.on_join_request")),
    )
    _mutate(conn, lambda result: result.__setitem__("signal", "resident.wake"))
    _mutate(conn, lambda result: result.__setitem__("signal", 1))
    assert _tables(conn) == []


def test_a_bad_scope_key_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("scope_key"))
    _mutate(conn, lambda result: result.__setitem__("scope_key", ""))
    _mutate(conn, lambda result: result.__setitem__("scope_key", "fee"))
    _mutate(conn, lambda result: result.__setitem__("scope_key", _Text("fee")))
    _mutate(conn, lambda result: result.__setitem__("scope_key", _Text("other")))
    _mutate(conn, lambda result: result.__setitem__("scope_key", 1))
    assert _tables(conn) == []


def test_a_scope_key_subclass_of_an_allowed_key_records_the_plain_key() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.__setitem__("scope_key", _Text("node_id")),
    )
    assert created["scope_key"] == "node_id"
    assert type(created["scope_key"]) is not str
    assert _rows(conn) == [_row(scope_key="node_id")]


def test_a_true_bit_that_is_not_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("subscribed", False))
    _mutate(conn, lambda result: result.__setitem__("subscribed", 1))
    _mutate(conn, lambda result: result.__setitem__("subscribed", _Text("yes")))
    _mutate(conn, lambda result: result.__setitem__("permitted", False))
    _mutate(conn, lambda result: result.__setitem__("permitted", "yes"))
    assert _tables(conn) == []


def test_a_false_bit_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("delivers", True))
    _mutate(conn, lambda result: result.__setitem__("delivers", 0))
    _mutate(conn, lambda result: result.__setitem__("delivers", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("payload_kept", True))
    _mutate(conn, lambda result: result.__setitem__("payload_kept", "no"))
    assert _tables(conn) == []


def test_a_missing_bit_records_the_row_default() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("subscribed")
        result.pop("permitted")
        result.pop("delivers")
        result.pop("payload_kept")

    created = _with(conn, dropped)
    assert "subscribed" not in created
    assert "permitted" not in created
    assert "delivers" not in created
    assert "payload_kept" not in created
    assert _rows(conn) == [JOIN]


def test_a_kind_that_is_not_plugin_signal_event_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_event_ack"))
    assert _tables(conn) == []


def test_a_kind_subclass_of_plugin_signal_event_is_history_rewrite() -> None:
    conn = _private()
    _mutate(
        conn,
        lambda result: result.__setitem__("kind", _Text("plugin_signal_event")),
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
    assert _rows(conn) == [JOIN]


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
    assert _rows(conn) == [JOIN]


def test_a_stored_bit_that_is_true_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("event-unstored")

    created = _with(conn, named)
    assert created["stored"] == "event-unstored"
    assert _tables(conn) == []


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("joins", True))
    _mutate(conn, lambda result: result.__setitem__("keeps_payload", True))
    _mutate(conn, lambda result: result.__setitem__("stores", True))
    _mutate(conn, lambda result: result.__setitem__("holds_sol", _Text("no")))
    _mutate(conn, lambda result: result.__setitem__("fee", _Text("event-secret")))
    _mutate(conn, lambda result: result.__setitem__("balance", True))
    _mutate(conn, lambda result: result.__setitem__("internal_economy", True))
    _mutate(conn, lambda result: result.__setitem__("plugin_object_semantics", True))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def marked(result: dict[str, object]) -> None:
        result["keeps_payload"] = False
        result["stores"] = False
        result["balance"] = False
        result["fee"] = False
        result["internal_economy"] = False
        result["plugin_object_semantics"] = False

    created = _with(conn, marked)
    assert created["keeps_payload"] is False
    assert created["fee"] is False
    assert created["kind"] == "plugin_signal_event"
    assert _rows(conn) == [JOIN]
    _stays_off(_dump(conn))


def test_a_missing_closed_flag_still_records_the_row() -> None:
    conn = _private()

    def dropped(result: dict[str, object]) -> None:
        result.pop("joins")
        result.pop("holds_sol")
        result.pop("writes_balance")
        result.pop("routes_sol")
        result.pop("stored")

    created = _with(conn, dropped)
    assert "joins" not in created
    assert "stored" not in created
    assert _rows(conn) == [JOIN]


def test_a_present_accepted_bit_that_is_true_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("accepted", True))
    assert created["accepted"] is True
    assert _rows(conn) == [JOIN]


def test_a_false_accepted_bit_on_the_result_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", 1))
    assert _tables(conn) == []


def test_a_different_delivers_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("delivers", True))
    assert _dump(conn) == before
    assert _rows(conn) == [JOIN]


def test_a_planted_payload_kept_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(JOIN)
    planted[8] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_signal_event ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_subscribed_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(JOIN)
    planted[5] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_signal_event ({_COLUMNS})
        VALUES ({', '.join('?' for _ in planted)})
        """,
        tuple(planted),
    )
    before = _dump(conn)
    _mutate(conn, lambda result: None)
    assert _dump(conn) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_permitted_bit_that_differs_leaves_the_row() -> None:
    conn = _private()
    planted = list(JOIN)
    planted[6] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_signal_event ({_COLUMNS})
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
        INSERT INTO live_plugin_signal_event ({_COLUMNS})
        VALUES ({', '.join('?' for _ in JOIN)})
        """,
        JOIN,
    )
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(conn)
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_planted_accepted_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(JOIN)
    planted[9] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_plugin_signal_event ({_COLUMNS})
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
        conn.execute("UPDATE live_plugin_signal_event SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_plugin_signal_event")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before


def test_positional_arguments_are_refused() -> None:
    conn = _private()
    try:
        live.store_plugin_signal_event(conn, "bouncer")
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
