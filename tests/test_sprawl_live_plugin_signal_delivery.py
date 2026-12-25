"""A plugin signal delivery is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_plugin_signal_delivery as live  # noqa: E402
import sprawl_plugin_signal_delivery as delivery  # noqa: E402


class _Text(str):
    pass


class _Scope(dict):
    pass


def _row(
    session: str = "one_shot",
    signal: str = "room.on_join_request",
    room_id: str = "room-1",
    *,
    scope: str = "room_id",
    permission: str = "room.join_request_inspect",
    fidelity: str = "recover",
) -> tuple[object, ...]:
    return (
        "plugin_signal_delivery",
        session,
        signal,
        scope,
        room_id,
        permission,
        fidelity,
        1,
        1,
    )


LINE = _row()
RESIDENT = _row("resident")
OTHER = _row(room_id="room-2")
SPACED = _row(room_id=" room-9 ")
WAKE = _row(
    "resident",
    "resident.wake",
    "",
    scope="",
    permission="",
    fidelity="latest",
)

_COLUMNS = """
    kind, session, signal, scope, room_id, permission, fidelity,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-plugin-signal-delivery-")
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
        "session": "one_shot",
        "signal": "room.on_join_request",
        "scope": {"room_id": "room-1"},
        "room_id": "room-1",
    }
    fields.update(overrides)
    return fields


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_plugin_signal_delivery(conn, **_named(**overrides))


def _wake(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "session": "resident",
        "signal": "resident.wake",
        "scope": {},
        "room_id": "room-1",
    }
    fields.update(overrides)
    return live.store_plugin_signal_delivery(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_plugin_signal_delivery
            ORDER BY session, signal, room_id
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _save(conn, **overrides)
    except delivery.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)
    assert _tables(conn) == []


def _reading(
    result: dict[str, object],
    *,
    session: str = "one_shot",
    signal: str = "room.on_join_request",
    room_id: str = "room-1",
    scope: str = "room_id",
    permission: str = "room.join_request_inspect",
    fidelity: str = "recover",
) -> None:
    assert result["kind"] == "plugin_signal_delivery"
    assert type(result["kind"]) is str
    assert result["readable"] is True
    assert result["stored"] is False
    assert "accepted" not in result
    assert result["subscribed"] is False
    assert result["joins"] is False
    assert result["delivers"] is False
    assert result["freezes_catalog"] is False
    assert result["session"] == session
    assert type(result["session"]) is str
    assert result["signal"] == signal
    assert type(result["signal"]) is str
    assert result["scope"] == scope
    assert type(result["scope"]) is str
    assert result["room_id"] == room_id
    assert type(result["room_id"]) is str
    assert result["permission"] == permission
    assert result["fidelity"] == fidelity
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "delivery-secret" not in repr(result)


def _stays_off(dumped: str) -> None:
    assert "delivery-secret" not in dumped
    assert "subscribed" not in dumped
    assert "joins" not in dumped
    assert "delivers" not in dumped
    assert "freezes_catalog" not in dumped
    assert "subscribes" not in dumped
    assert "stores" not in dumped
    assert "freezes" not in dumped
    assert "replays" not in dumped
    assert "names_room" not in dumped
    assert "permitted" not in dumped
    assert "holds_sol" not in dumped
    assert "writes_balance" not in dumped
    assert "routes_sol" not in dumped
    assert "stored" not in dumped
    assert "balance" not in dumped
    assert "internal_economy" not in dumped
    assert "plugin_object_semantics" not in dumped
    assert "fee" not in dumped
    assert "lamport" not in dumped
    assert "solana" not in dumped
    assert "node_id" not in dumped
    assert "user_id" not in dumped


def _with(conn: sqlite3.Connection, change, save=_save) -> dict[str, object]:
    original = live.check_plugin_signal_delivery

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_signal_delivery = wrapped
    try:
        return save(conn)
    finally:
        live.check_plugin_signal_delivery = original


def _mutate(conn: sqlite3.Connection, change, save=_save) -> None:
    original = live.check_plugin_signal_delivery

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        change(result)
        return result

    live.check_plugin_signal_delivery = wrapped
    try:
        try:
            save(conn)
        except delivery.ObservationError as exc:
            assert exc.code == "history_rewrite"
        else:
            raise AssertionError("history_rewrite")
    finally:
        live.check_plugin_signal_delivery = original


def test_a_delivery_is_stored_after_the_check_accepts_it() -> None:
    conn = _private()
    created = _save(conn)
    _reading(created)
    assert _rows(conn) == [LINE]
    assert _tables(conn) == ["live_plugin_signal_delivery"]
    _stays_off(_dump(conn))


def test_the_same_delivery_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _save(
        conn,
        replays=True,
        names_room=True,
        permitted=True,
        subscribes=False,
        joins=False,
        stores=False,
        freezes=False,
        holds_sol=False,
        writes_balance=False,
        routes_sol=False,
    )
    _reading(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LINE]


def test_another_room_is_another_row() -> None:
    conn = _private()
    _save(conn)
    other = _save(
        conn,
        scope={"room_id": "room-2"},
        room_id="room-2",
    )
    _reading(other, room_id="room-2")
    assert _rows(conn) == [LINE, OTHER]


def test_another_session_is_another_row() -> None:
    conn = _private()
    _save(conn)
    resident = _save(conn, session="resident")
    _reading(resident, session="resident")
    assert _rows(conn) == [LINE, RESIDENT]


def test_a_one_shot_room_keeps_the_spaces_the_check_compared() -> None:
    conn = _private()
    created = _save(
        conn,
        scope={"room_id": " room-9 "},
        room_id=" room-9 ",
    )
    _reading(created, room_id=" room-9 ")
    assert _rows(conn) == [SPACED]


def test_a_resident_room_is_the_stripped_text() -> None:
    conn = _private()
    created = _save(
        conn,
        session="resident",
        scope={"room_id": " room-1 "},
        room_id="room-1",
    )
    _reading(created, session="resident", room_id="room-1")
    again = _save(conn, session="resident")
    _reading(again, session="resident")
    assert _rows(conn) == [RESIDENT]


def test_a_wake_stores_an_empty_room() -> None:
    conn = _private()
    created = _wake(conn)
    _reading(
        created,
        session="resident",
        signal="resident.wake",
        room_id="",
        scope="",
        permission="",
        fidelity="latest",
    )
    assert created["delivers"] is False
    again = _wake(conn, room_id="room-2")
    assert again["room_id"] == ""
    assert _rows(conn) == [WAKE]
    _stays_off(_dump(conn))


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_session", session=1, subscribes=True)
    _refuses(conn, "bad_session", session="")
    _refuses(conn, "bad_session", session=_Text("one_shot"))
    _refuses(conn, "subscribes", subscribes="yes", joins=True)
    _refuses(conn, "does_not_subscribe", subscribes=True, joins=True)
    _refuses(conn, "joins", joins="yes", stores=True)
    _refuses(conn, "does_not_join", joins=True, stores=True)
    _refuses(conn, "stores", stores="yes", freezes=True)
    _refuses(conn, "does_not_store", stores=True, freezes=True)
    _refuses(conn, "freezes", freezes="yes", holds_sol=True)
    _refuses(conn, "does_not_freeze", freezes=True, holds_sol=True)
    _refuses(conn, "holds_sol", holds_sol="yes", writes_balance=True)
    _refuses(conn, "holds_sol", holds_sol=True, writes_balance=True)
    _refuses(conn, "writes_balance", writes_balance="yes", routes_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True, routes_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "permitted", permitted="yes", signal="")
    _refuses(conn, "unsupported_signal", signal="", replays="yes")
    _refuses(conn, "unsupported_signal", signal=_Text("room.on_join_request"))
    _refuses(
        conn,
        "unsupported_signal",
        signal="resident.wake",
        scope={},
        replays=True,
    )
    _refuses(conn, "replays", replays="yes", names_room=True)
    _refuses(conn, "names_room", names_room="yes")
    _refuses(
        conn,
        "unsupported_signal",
        signal=" room.on_join_request",
    )
    _refuses(conn, "unsupported_signal", signal="room.on_message")
    _refuses(
        conn,
        "scope_mismatch",
        room_id=1,
        permitted=False,
    )
    _refuses(conn, "scope_mismatch", room_id="", scope={"room_id": ""})
    _refuses(conn, "scope_mismatch", scope=["room_id"])
    _refuses(
        conn,
        "scope_mismatch",
        scope={"room_id": "room-1", "extra": "delivery-secret"},
    )
    _refuses(
        conn,
        "scope_mismatch",
        scope={"room_id": _Text("room-1")},
    )
    _refuses(
        conn,
        "scope_mismatch",
        scope={"room_id": " room-1 "},
        room_id="room-1",
    )
    _refuses(conn, "permission_denied", permitted=False)
    assert _tables(conn) == []


def test_a_resident_refusal_writes_nothing() -> None:
    conn = _private()
    try:
        live.store_plugin_signal_delivery(
            conn,
            session="resident",
            signal="",
            scope={},
        )
    except delivery.ObservationError as exc:
        assert exc.code == "resident_signal_rejected"
    else:
        raise AssertionError("resident_signal_rejected")
    try:
        live.store_plugin_signal_delivery(
            conn,
            session="resident",
            signal="room.on_message",
            scope={"room_id": "room-1"},
            room_id="room-1",
            replays="yes",
        )
    except delivery.ObservationError as exc:
        assert exc.code == "replays"
    else:
        raise AssertionError("replays")
    try:
        _wake(conn, replays=True, names_room=True)
    except delivery.ObservationError as exc:
        assert exc.code == "wakes_not_replayed"
    else:
        raise AssertionError("wakes_not_replayed")
    try:
        _wake(conn, names_room=True, scope={"room_id": "delivery-secret"})
    except delivery.ObservationError as exc:
        assert exc.code == "not_a_room_event"
    else:
        raise AssertionError("not_a_room_event")
    try:
        _wake(conn, scope=_Scope())
    except delivery.ObservationError as exc:
        assert exc.code == "resident_scope_rejected"
    else:
        raise AssertionError("resident_scope_rejected")
    try:
        _wake(conn, scope={"room_id": "delivery-secret"})
    except delivery.ObservationError as exc:
        assert exc.code == "resident_scope_rejected"
    else:
        raise AssertionError("resident_scope_rejected")
    try:
        _save(
            conn,
            session="resident",
            scope={"room_id": "room-2"},
            permitted=False,
        )
    except delivery.ObservationError as exc:
        assert exc.code == "resident_scope_rejected"
    else:
        raise AssertionError("resident_scope_rejected")
    try:
        _save(conn, session="resident", room_id="   ", scope={"room_id": "   "})
    except delivery.ObservationError as exc:
        assert exc.code == "resident_scope_rejected"
    else:
        raise AssertionError("resident_scope_rejected")
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    created = _with(conn, lambda result: result.__setitem__("stored", _Text("no")))
    assert type(created["stored"]) is _Text
    assert _dump(conn) == before


def test_a_true_stored_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("stored", True))
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("kind"))
    assert "kind" not in created
    assert _rows(conn) == [LINE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("kind", "plugin_client_op"))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("plugin_signal_delivery")))
    _mutate(conn, lambda result: result.__setitem__("kind", _Text("other")))
    assert _tables(conn) == []


def test_a_missing_readable_still_records_the_row() -> None:
    conn = _private()
    created = _with(conn, lambda result: result.pop("readable"))
    assert "readable" not in created
    assert _rows(conn) == [LINE]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("readable", False))
    _mutate(conn, lambda result: result.__setitem__("readable", "yes"))
    assert _tables(conn) == []


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn)
    assert "accepted" not in created
    assert _rows(conn) == [LINE]


def test_a_false_accepted_bit_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.__setitem__("accepted", False))
    _mutate(conn, lambda result: result.__setitem__("accepted", "yes"))
    assert _tables(conn) == []


def test_a_bad_identity_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("session"))
    _mutate(conn, lambda result: result.__setitem__("session", ""))
    _mutate(conn, lambda result: result.__setitem__("session", _Text("one_shot")))
    _mutate(conn, lambda result: result.pop("signal"))
    _mutate(conn, lambda result: result.__setitem__("signal", "room.on_message"))
    _mutate(conn, lambda result: result.__setitem__("signal", _Text("room.on_join_request")))
    _mutate(conn, lambda result: result.__setitem__("session", "one_shot"), _wake)
    assert _tables(conn) == []


def test_a_bad_subject_is_history_rewrite() -> None:
    conn = _private()
    _mutate(conn, lambda result: result.pop("room_id"))
    _mutate(conn, lambda result: result.__setitem__("room_id", ""))
    _mutate(conn, lambda result: result.__setitem__("room_id", _Text("room-1")))
    _mutate(
        conn,
        lambda result: result.__setitem__("room_id", " room-1 "),
        lambda conn: _save(conn, session="resident"),
    )
    _mutate(conn, lambda result: result.__setitem__("scope", ""))
    _mutate(conn, lambda result: result.__setitem__("scope", _Text("room_id")))
    _mutate(conn, lambda result: result.__setitem__("permission", ""))
    _mutate(conn, lambda result: result.__setitem__("fidelity", "latest"))
    _mutate(conn, lambda result: result.__setitem__("fidelity", _Text("recover")))
    _mutate(conn, lambda result: result.__setitem__("room_id", "room-1"), _wake)
    _mutate(conn, lambda result: result.__setitem__("scope", "room_id"), _wake)
    _mutate(
        conn,
        lambda result: result.__setitem__("permission", "room.join_request_inspect"),
        _wake,
    )
    _mutate(conn, lambda result: result.__setitem__("fidelity", "recover"), _wake)
    assert _tables(conn) == []


def test_a_missing_subject_label_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: (
            result.pop("scope"),
            result.pop("permission"),
            result.pop("fidelity"),
        ),
    )
    assert "scope" not in created
    assert "permission" not in created
    assert "fidelity" not in created
    assert _rows(conn) == [LINE]
    wake = _with(
        conn,
        lambda result: (
            result.pop("scope"),
            result.pop("room_id"),
            result.pop("permission"),
            result.pop("fidelity"),
        ),
        _wake,
    )
    assert wake["signal"] == "resident.wake"
    assert _rows(conn) == [LINE, WAKE]


def test_a_closed_flag_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()
    for name in (
        "subscribed",
        "joins",
        "delivers",
        "freezes_catalog",
        "subscribes",
        "stores",
        "freezes",
        "replays",
        "names_room",
        "permitted",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "balance",
        "internal_economy",
        "plugin_object_semantics",
        "fee",
    ):
        _mutate(conn, lambda result, name=name: result.__setitem__(name, True))
        _mutate(conn, lambda result, name=name: result.__setitem__(name, _Text("no")))
    assert _tables(conn) == []


def test_a_false_closed_flag_still_records_the_row() -> None:
    conn = _private()
    created = _with(
        conn,
        lambda result: result.update(
            {
                "subscribed": False,
                "joins": False,
                "delivers": False,
                "freezes_catalog": False,
                "replays": False,
                "names_room": False,
                "permitted": False,
                "holds_sol": False,
                "fee": False,
                "balance": False,
            }
        ),
    )
    _reading(created)
    assert _rows(conn) == [LINE]
    _stays_off(_dump(conn))


def test_a_different_fidelity_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = _dump(conn)
    _mutate(conn, lambda result: result.__setitem__("fidelity", "latest"))
    assert _dump(conn) == before
    assert _rows(conn) == [LINE]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "UPDATE live_plugin_signal_delivery SET readable = 0"
        )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM live_plugin_signal_delivery")
    assert _rows(conn) == [LINE]
