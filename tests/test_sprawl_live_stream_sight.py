"""A stream sight is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_sight as live  # noqa: E402
import sprawl_stream_sight as sight  # noqa: E402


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
    viewer_id: str = "viewer-1",
    body_id: str = "body-1",
    viewer_room_id: str | None = "room-1",
    body_room_id: str | None = "room-1",
    sight_meters: bytes | None = None,
    blocking: int = 0,
    in_stream: int = 1,
    grants_room: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_sight",
        "node-1",
        viewer_id,
        body_id,
        viewer_room_id,
        body_room_id,
        _i(10) if sight_meters is None else sight_meters,
        blocking,
        in_stream,
        grants_room,
        1,
        1,
    )


SIGHT = _row()
FLOAT_SIGHT = _row(sight_meters=_f(10.0))
ZERO = _row(sight_meters=_i(0))
ZERO_FLOAT = _row(sight_meters=_f(0.0))
ZERO_OUT = _row(sight_meters=_i(0), in_stream=0)
QUIET = _row(viewer_room_id=None, body_room_id=None)
ONE_SIDE = _row(viewer_room_id=None)
OUT = _row(in_stream=0)
WALL = _row(blocking=1, in_stream=0)
OPEN = _row(body_room_id="room-2")
CLOSED = _row(body_room_id="room-2", in_stream=0)
OTHER_VIEWER = _row(viewer_id="viewer-2")
OTHER_BODY = _row(body_id="body-2")

_COLUMNS = """
    kind, node_id, viewer_id, body_id,
    viewer_room_id, body_room_id, sight_meters,
    blocking, in_stream, grants_room, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "body_id": "body-1",
        "viewer_room_id": "room-1",
        "body_room_id": "room-1",
        "viewer_x": 0,
        "viewer_y": 0,
        "viewer_z": 0,
        "body_x": 1,
        "body_y": 0,
        "body_z": 0,
        "sight_meters": 10,
        "line_open": True,
        "blocking": False,
    }
    fields.update(overrides)
    return live.store_stream_sight(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_sight'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_sight
            ORDER BY node_id, viewer_id, body_id,
                viewer_room_id, body_room_id, sight_meters,
                blocking, in_stream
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
    original = live.check_stream_sight

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_sight = wrapped
    try:
        with pytest.raises(sight.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_sight = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_stream_sight

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_sight = wrapped
    try:
        return _save(conn)
    finally:
        live.check_stream_sight = original


def test_looking_does_not_join_and_keeps_the_body_room() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_sight"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["grants_room"] is False
    assert created["in_stream"] is True
    assert created["blocking"] is False
    assert created["body_room_id"] == "room-1"
    assert created["viewer_room_id"] == "room-1"
    assert created["sight_meters"] == 10
    assert created["viewer_id"] == "viewer-1"
    assert "viewer_x" not in created
    assert "body_x" not in created
    assert "line_open" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert again["in_stream"] is True
    assert _rows(conn) == [SIGHT]


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(conn, sight_meters=10.0)
    other = _save(conn, viewer_id="viewer-2")
    body = _save(conn, body_id="body-2")
    assert whole["sight_meters"] == 10
    assert floated["sight_meters"] == 10.0
    assert floated["in_stream"] is True
    assert other["viewer_id"] == "viewer-2"
    assert body["body_id"] == "body-2"
    assert body["grants_room"] is False
    assert _rows(conn) == [
        FLOAT_SIGHT,
        SIGHT,
        OTHER_BODY,
        OTHER_VIEWER,
    ]


def test_zero_meters_is_a_row() -> None:
    conn = _private()
    touched = _save(conn, body_x=0, sight_meters=0)
    away = _save(conn, sight_meters=0)
    floated = _save(conn, body_x=0, sight_meters=0.0)
    assert touched["sight_meters"] == 0
    assert touched["in_stream"] is True
    assert away["sight_meters"] == 0
    assert away["in_stream"] is False
    assert floated["sight_meters"] == 0.0
    assert floated["in_stream"] is True
    assert _rows(conn) == [ZERO_FLOAT, ZERO_OUT, ZERO]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    quiet = _save(conn, viewer_room_id=None, body_room_id=None)
    assert named["body_room_id"] == "room-1"
    assert quiet["viewer_room_id"] is None
    assert quiet["body_room_id"] is None
    assert quiet["in_stream"] is True
    assert quiet["grants_room"] is False
    again = _save(conn, viewer_room_id=None, body_room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [QUIET, SIGHT]


def test_a_named_room_on_either_side_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    one = _save(conn, viewer_room_id=None, line_open=True)
    assert named["viewer_room_id"] == "room-1"
    assert one["viewer_room_id"] is None
    assert one["body_room_id"] == "room-1"
    assert one["in_stream"] is True
    assert one["joins"] is False
    assert _rows(conn) == [ONE_SIDE, SIGHT]


def test_true_and_false_blocking_are_different_rows() -> None:
    conn = _private()
    clear = _save(conn)
    wall = _save(conn, blocking=True)
    assert clear["blocking"] is False
    assert clear["in_stream"] is True
    assert wall["blocking"] is True
    assert wall["in_stream"] is False
    assert wall["grants_room"] is False
    again = _save(conn, blocking=True)
    assert again["stored"] is False
    assert _rows(conn) == [SIGHT, WALL]


def test_true_and_false_in_stream_are_different_rows() -> None:
    conn = _private()
    inside = _save(conn)
    outside = _save(conn, body_x=100)
    assert inside["in_stream"] is True
    assert outside["in_stream"] is False
    assert outside["blocking"] is False
    assert outside["sight_meters"] == 10
    assert "body_x" not in outside
    again = _save(conn, body_x=100)
    assert again["stored"] is False
    assert _rows(conn) == [OUT, SIGHT]


def test_an_open_line_crosses_and_a_closed_line_does_not() -> None:
    conn = _private()
    opened = _save(conn, body_room_id="room-2", line_open=True)
    closed = _save(conn, body_room_id="room-2", line_open=False)
    assert opened["body_room_id"] == "room-2"
    assert opened["in_stream"] is True
    assert opened["joins"] is False
    assert opened["grants_room"] is False
    assert closed["body_room_id"] == "room-2"
    assert closed["in_stream"] is False
    assert "line_open" not in opened
    assert "line_open" not in closed
    assert _rows(conn) == [CLOSED, OPEN]


def test_the_line_stays_off_the_row() -> None:
    conn = _private()
    opened = _save(conn, line_open=True)
    closed = _save(conn, line_open=False)
    assert opened["in_stream"] is True
    assert closed["in_stream"] is True
    assert closed["stored"] is False
    assert _rows(conn) == [SIGHT]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"viewer_x": float("nan")}, "id_missing"),
        ({"viewer_y": float("inf")}, "id_missing"),
        ({"viewer_z": True}, "id_missing"),
        ({"body_x": "1"}, "id_missing"),
        ({"body_y": _Whole(0)}, "id_missing"),
        ({"body_z": None}, "id_missing"),
        ({"body_z": float("-inf")}, "id_missing"),
        ({"sight_meters": -1}, "id_missing"),
        ({"sight_meters": -0.1}, "id_missing"),
        ({"sight_meters": True}, "id_missing"),
        ({"sight_meters": "10"}, "id_missing"),
        ({"sight_meters": _Whole(10)}, "id_missing"),
        ({"sight_meters": None}, "id_missing"),
        ({"sight_meters": float("nan")}, "id_missing"),
        ({"line_open": None}, "bad_line"),
        ({"line_open": 1}, "bad_line"),
        ({"line_open": "yes"}, "bad_line"),
        ({"blocking": None}, "bad_blocking"),
        ({"blocking": 1}, "bad_blocking"),
        ({"blocking": "no"}, "bad_blocking"),
        ({"grants_room": True}, "does_not_grant"),
        ({"grants_room": None}, "does_not_grant"),
        ({"grants_room": 1}, "does_not_grant"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"viewer_id": ""}, "id_missing"),
        ({"viewer_id": None}, "id_missing"),
        ({"viewer_id": _Text("viewer-1")}, "id_missing"),
        ({"body_id": ""}, "id_missing"),
        ({"body_id": None}, "id_missing"),
        ({"body_id": _Text("body-1")}, "id_missing"),
        ({"viewer_room_id": ""}, "id_missing"),
        ({"viewer_room_id": _Text("room-1")}, "id_missing"),
        ({"viewer_room_id": 1}, "id_missing"),
        ({"body_room_id": ""}, "id_missing"),
        ({"body_room_id": _Text("room-1")}, "id_missing"),
        ({"body_room_id": 1}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(sight.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(sight.ObservationError) as bad_store:
        live.store_stream_sight(
            None,
            node_id="node-1",
            viewer_id="sight-secret",
            body_id="body-1",
            viewer_room_id="room-1",
            body_room_id="room-1",
            viewer_x=0,
            viewer_y=0,
            viewer_z=0,
            body_x=1,
            body_y=0,
            body_z=0,
            sight_meters=10,
            line_open=True,
            blocking=False,
            grants_room=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [SIGHT]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [SIGHT]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [SIGHT]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [SIGHT]


def test_a_missing_grants_room_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["grants_room"]

    created = _with(conn, drop)
    assert "grants_room" not in created
    assert _rows(conn) == [SIGHT]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_delivery"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_sight")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "viewer_id", "body_id"):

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
    for field in ("viewer_room_id", "body_room_id"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def empty(result: dict[str, object], name: str = field) -> None:
            result[name] = ""

        _mutate(conn, empty)

        def subclass(result: dict[str, object], name: str = field) -> None:
            result[name] = _Text("room-1")

        _mutate(conn, subclass)

        def counted(result: dict[str, object], name: str = field) -> None:
            result[name] = 1

        _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_span_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["sight_meters"]

    _mutate(conn, missing)

    def named(result: dict[str, object]) -> None:
        result["sight_meters"] = "10"

    _mutate(conn, named)

    def flagged(result: dict[str, object]) -> None:
        result["sight_meters"] = True

    _mutate(conn, flagged)

    def empty(result: dict[str, object]) -> None:
        result["sight_meters"] = None

    _mutate(conn, empty)

    def infinite(result: dict[str, object]) -> None:
        result["sight_meters"] = float("nan")

    _mutate(conn, infinite)
    assert _tables(conn) == []


def test_a_negative_span_is_history_rewrite() -> None:
    conn = _private()

    def whole(result: dict[str, object]) -> None:
        result["sight_meters"] = -1

    _mutate(conn, whole)

    def floated(result: dict[str, object]) -> None:
        result["sight_meters"] = -0.1

    _mutate(conn, floated)
    assert _tables(conn) == []


def test_a_blocking_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["blocking"]

    _mutate(conn, missing)

    def counted(result: dict[str, object]) -> None:
        result["blocking"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_an_in_stream_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["in_stream"]

    _mutate(conn, missing)

    def counted(result: dict[str, object]) -> None:
        result["in_stream"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_grants_room_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["grants_room"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["grants_room"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_position_is_history_rewrite() -> None:
    conn = _private()
    for field in (
        "viewer_x",
        "viewer_y",
        "viewer_z",
        "body_x",
        "body_y",
        "body_z",
    ):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = 1

        _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_position_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["viewer_x"] = None
        result["viewer_y"] = None
        result["viewer_z"] = None
        result["body_x"] = None
        result["body_y"] = None
        result["body_z"] = None

    created = _with(conn, named)
    assert created["viewer_x"] is None
    assert created["body_z"] is None
    assert _rows(conn) == [SIGHT]
    dumped = repr(_rows(conn))
    assert "viewer_x" not in dumped
    assert "viewer_y" not in dumped
    assert "viewer_z" not in dumped
    assert "body_x" not in dumped
    assert "body_y" not in dumped
    assert "body_z" not in dumped


def test_a_planted_line_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["line_open"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_line_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["line_open"] = None

    created = _with(conn, named)
    assert created["line_open"] is None
    assert _rows(conn) == [SIGHT]
    assert "line_open" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("sight-unstored")

    created = _with(conn, named)
    assert created["stored"] == "sight-unstored"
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
    assert _rows(conn) == [SIGHT]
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
    assert _rows(conn) == [SIGHT]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_grants_room_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SIGHT)
    planted[9] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_sight ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_the_same_eight_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["in_stream"] is True
    assert again["grants_room"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_sight SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_sight")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
