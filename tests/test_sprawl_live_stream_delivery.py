"""A stream delivery is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_delivery as live  # noqa: E402
import sprawl_stream_delivery as delivery  # noqa: E402


class _Text(str):
    pass


class _Whole(int):
    pass


def _i(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _f(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


def _row(
    *,
    connection_id: str = "connection-1",
    body_id: str = "body-1",
    room_id: str | None = "room-1",
    position_x: bytes | None = None,
    position_y: bytes | None = None,
    position_z: bytes | None = None,
    action: str = "carry",
    hint: str | None = None,
    shared: int = 0,
    position_stays: int = 1,
    shown: int | None = None,
    speech: int | None = None,
) -> tuple[object, ...]:
    if shown is None:
        shown = 1 if action in ("carry", "drop_speech", "hint") else 0
    if speech is None:
        speech = 1 if action in ("carry", "hint") else 0
    return (
        "stream_delivery",
        "node-1",
        connection_id,
        body_id,
        _i(1) if position_x is None else position_x,
        _i(2) if position_y is None else position_y,
        _i(3) if position_z is None else position_z,
        room_id,
        action,
        hint,
        shared,
        position_stays,
        shown,
        speech,
        1,
        1,
    )


CARRY = _row()
FLOAT_CARRY = _row(
    position_x=_f(1.0),
    position_y=_f(2.0),
    position_z=_f(3.0),
)
PARTIAL = _row(position_x=_f(1.0))
QUIET = _row(room_id=None)
OTHER_CONNECTION = _row(connection_id="connection-2")
OTHER_BODY = _row(body_id="body-2")
DROP_BODY = _row(action="drop_body")
DROP_SPEECH = _row(action="drop_speech")
HIDE = _row(action="hide")
HINT = _row(action="hint", hint="draw")
OTHER_HINT = _row(action="hint", hint="wave")
LONG_HINT = _row(action="hint", hint="d" * 240)

_COLUMNS = """
    kind, node_id, connection_id, body_id,
    position_x, position_y, position_z, room_id,
    action, hint, shared, position_stays, shown, speech,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "connection_id": "connection-1",
        "body_id": "body-1",
        "room_id": "room-1",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "action": "carry",
        "granted": True,
        "after_tick": True,
    }
    fields.update(overrides)
    return live.store_stream_delivery(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_delivery'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_delivery
            ORDER BY node_id, connection_id, body_id,
                position_x, position_y, position_z, room_id, action, hint
            """
        )
    ]


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _mutate(conn: sqlite3.Connection, edit) -> None:
    original = live.check_stream_delivery

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_delivery = wrapped
    try:
        with pytest.raises(delivery.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_delivery = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_stream_delivery

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_delivery = wrapped
    try:
        return _save(conn)
    finally:
        live.check_stream_delivery = original


def test_the_copy_is_for_one_connection() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_delivery"
    assert created["stored"] is False
    assert created["shared"] is False
    assert created["position_stays"] is True
    assert created["shown"] is True
    assert created["speech"] is True
    assert created["action"] == "carry"
    assert created["hint"] is None
    assert created["joins"] is False
    assert created["position_x"] == 1
    assert created["position_z"] == 3
    assert created["connection_id"] == "connection-1"
    assert "granted" not in created
    assert "after_tick" not in created
    assert "rewrites_position" not in created
    assert "pixels" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [CARRY]


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(
        conn,
        position_x=1.0,
        position_y=2.0,
        position_z=3.0,
    )
    partial = _save(conn, position_x=1.0)
    other = _save(conn, connection_id="connection-2")
    body = _save(conn, body_id="body-2")
    assert whole["position_x"] == 1
    assert floated["position_x"] == 1.0
    assert floated["position_z"] == 3.0
    assert floated["shown"] is True
    assert partial["position_x"] == 1.0
    assert partial["position_y"] == 2
    assert other["connection_id"] == "connection-2"
    assert body["body_id"] == "body-2"
    assert body["speech"] is True
    assert _rows(conn) == [
        FLOAT_CARRY,
        PARTIAL,
        CARRY,
        OTHER_BODY,
        OTHER_CONNECTION,
    ]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    quiet = _save(conn, room_id=None)
    assert named["room_id"] == "room-1"
    assert quiet["room_id"] is None
    assert quiet["position_stays"] is True
    assert quiet["stored"] is False
    again = _save(conn, room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [QUIET, CARRY]


def test_each_action_keeps_its_shown_and_speech() -> None:
    conn = _private()
    carry = _save(conn)
    dropped = _save(conn, action="drop_body")
    speech = _save(conn, action="drop_speech")
    hidden = _save(conn, action="hide")
    hinted = _save(conn, action="hint", hint="draw")
    other = _save(conn, action="hint", hint="wave")
    long = _save(conn, action="hint", hint="d" * 240)
    assert carry["shown"] is True
    assert carry["speech"] is True
    assert dropped["shown"] is False
    assert dropped["speech"] is False
    assert speech["shown"] is True
    assert speech["speech"] is False
    assert hidden["shown"] is False
    assert hidden["speech"] is False
    assert hinted["hint"] == "draw"
    assert hinted["shown"] is True
    assert hinted["speech"] is True
    assert other["hint"] == "wave"
    assert long["hint"] == "d" * 240
    again = _save(conn, action="hint", hint="draw")
    assert again["stored"] is False
    assert _rows(conn) == [
        CARRY,
        DROP_BODY,
        DROP_SPEECH,
        HIDE,
        LONG_HINT,
        HINT,
        OTHER_HINT,
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"position_x": float("nan")}, "id_missing"),
        ({"position_y": float("inf")}, "id_missing"),
        ({"position_z": True}, "id_missing"),
        ({"position_x": "1"}, "id_missing"),
        ({"position_x": _Whole(1)}, "id_missing"),
        ({"position_x": None}, "id_missing"),
        ({"action": "fly"}, "bad_action"),
        ({"action": ""}, "bad_action"),
        ({"action": None}, "bad_action"),
        ({"action": _Text("carry")}, "bad_action"),
        ({"action": 1}, "bad_action"),
        ({"granted": False}, "grant_required"),
        ({"granted": None}, "grant_required"),
        ({"granted": 1}, "grant_required"),
        ({"after_tick": False}, "after_the_tick"),
        ({"after_tick": None}, "after_the_tick"),
        ({"after_tick": 1}, "after_the_tick"),
        ({"shared": True}, "one_connection"),
        ({"shared": 1}, "one_connection"),
        ({"shared": None}, "one_connection"),
        ({"rewrites_position": True}, "position_stays"),
        ({"rewrites_position": 1}, "position_stays"),
        ({"rewrites_position": "no"}, "position_stays"),
        ({"hint": "draw"}, "bad_hint"),
        ({"action": "hint"}, "bad_hint"),
        ({"action": "hint", "hint": ""}, "bad_hint"),
        ({"action": "hint", "hint": "d" * 241}, "bad_hint"),
        ({"action": "hint", "hint": _Text("draw")}, "bad_hint"),
        ({"action": "hint", "hint": 1}, "bad_hint"),
        ({"joins": True}, "does_not_join"),
        ({"pixels": True}, "not_on_the_node"),
        ({"skeleton": True}, "not_on_the_node"),
        ({"camera": True}, "not_on_the_node"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"connection_id": ""}, "id_missing"),
        ({"connection_id": None}, "id_missing"),
        ({"connection_id": _Text("connection-1")}, "id_missing"),
        ({"body_id": ""}, "id_missing"),
        ({"body_id": None}, "id_missing"),
        ({"body_id": _Text("body-1")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(delivery.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(delivery.ObservationError) as bad_store:
        live.store_stream_delivery(
            None,
            node_id="node-1",
            connection_id="delivery-secret",
            body_id="body-1",
            room_id="room-1",
            position_x=1,
            position_y=2,
            position_z=3,
            action="delivery-secret",
            granted=True,
            after_tick=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1, pixels=1, skeleton=0, camera="no")
    assert created["joins"] is False
    assert "pixels" not in created
    assert _rows(conn) == [CARRY]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [CARRY]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [CARRY]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [CARRY]


def test_a_missing_shared_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["shared"]

    created = _with(conn, drop)
    assert "shared" not in created
    assert _rows(conn) == [CARRY]


def test_a_missing_position_stays_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["position_stays"]

    created = _with(conn, drop)
    assert "position_stays" not in created
    assert _rows(conn) == [CARRY]


def test_a_missing_shown_still_records_for_the_action() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["shown"]

    created = _with(conn, drop)
    assert "shown" not in created
    assert _rows(conn) == [CARRY]


def test_a_missing_speech_still_records_for_the_action() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["speech"]

    created = _with(conn, drop)
    assert "speech" not in created
    assert _rows(conn) == [CARRY]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_write"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_delivery")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "connection_id", "body_id"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def empty(result: dict[str, object], name: str = field) -> None:
            result[name] = ""

        _mutate(conn, empty)

        def subclass(result: dict[str, object], name: str = field) -> None:
            result[name] = _Text("kept")

        _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_room_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["room_id"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["room_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["room_id"] = _Text("room-1")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["room_id"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_measure_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()
    for field in ("position_x", "position_y", "position_z"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def flag(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, flag)

        def text(result: dict[str, object], name: str = field) -> None:
            result[name] = "1"

        _mutate(conn, text)

        def infinite(result: dict[str, object], name: str = field) -> None:
            result[name] = float("nan")

        _mutate(conn, infinite)
    assert _tables(conn) == []


def test_a_bad_action_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["action"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["action"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["action"] = _Text("carry")

    _mutate(conn, subclass)

    def other(result: dict[str, object]) -> None:
        result["action"] = "fly"

    _mutate(conn, other)
    assert _tables(conn) == []


def test_a_bad_hint_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["hint"]

    _mutate(conn, missing)

    def named(result: dict[str, object]) -> None:
        result["hint"] = "draw"

    _mutate(conn, named)

    def empty(result: dict[str, object]) -> None:
        result["action"] = "hint"
        result["hint"] = ""
        result["shown"] = True
        result["speech"] = True

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["action"] = "hint"
        result["hint"] = _Text("draw")
        result["shown"] = True
        result["speech"] = True

    _mutate(conn, subclass)

    def long(result: dict[str, object]) -> None:
        result["action"] = "hint"
        result["hint"] = "d" * 241
        result["shown"] = True
        result["speech"] = True

    _mutate(conn, long)

    def quiet(result: dict[str, object]) -> None:
        result["action"] = "hint"
        result["hint"] = None
        result["shown"] = True
        result["speech"] = True

    _mutate(conn, quiet)
    assert _tables(conn) == []


def test_a_true_shared_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["shared"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["shared"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_false_position_stays_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["position_stays"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["position_stays"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_shown_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["shown"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["shown"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_speech_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["speech"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["speech"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_grant_is_history_rewrite() -> None:
    conn = _private()
    for field in ("granted", "after_tick", "rewrites_position"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_grant_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["granted"] = None
        result["after_tick"] = None
        result["rewrites_position"] = None

    created = _with(conn, named)
    assert created["granted"] is None
    assert created["after_tick"] is None
    assert created["rewrites_position"] is None
    assert _rows(conn) == [CARRY]
    assert "granted" not in repr(_rows(conn))
    assert "after_tick" not in repr(_rows(conn))
    assert "rewrites_position" not in repr(_rows(conn))


def test_a_planted_pixel_is_history_rewrite() -> None:
    conn = _private()
    for field in ("pixels", "skeleton", "camera"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_pixel_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["pixels"] = None
        result["skeleton"] = None
        result["camera"] = None

    created = _with(conn, named)
    assert created["pixels"] is None
    assert created["skeleton"] is None
    assert created["camera"] is None
    assert _rows(conn) == [CARRY]
    assert "pixels" not in repr(_rows(conn))
    assert "skeleton" not in repr(_rows(conn))
    assert "camera" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("delivery-unstored")

    created = _with(conn, named)
    assert created["stored"] == "delivery-unstored"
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
    assert _rows(conn) == [CARRY]
    assert "closed" not in repr(_rows(conn))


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
    assert _rows(conn) == [CARRY]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, index: int, value: object) -> None:
    planted = list(CARRY)
    planted[index] = value
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_delivery ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_shared_that_differs_is_history_rewrite() -> None:
    _plant(_private(), 10, 1)


def test_a_planted_position_stays_that_differs_is_history_rewrite() -> None:
    _plant(_private(), 11, 0)


def test_a_planted_shown_that_differs_is_history_rewrite() -> None:
    _plant(_private(), 12, 0)


def test_a_planted_speech_that_differs_is_history_rewrite() -> None:
    _plant(_private(), 13, 0)


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_the_same_nine_do_not_write_again() -> None:
    conn = _private()
    _save(conn, action="hint", hint="draw")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, action="hint", hint="draw")
    assert again["stored"] is False
    assert again["shared"] is False
    assert again["position_stays"] is True
    assert again["shown"] is True
    assert again["speech"] is True
    assert again["hint"] == "draw"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_delivery SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_delivery")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
