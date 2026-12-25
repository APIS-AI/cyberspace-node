"""A stream tick is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_tick as live  # noqa: E402
import sprawl_stream_tick as tick  # noqa: E402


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
    body_id: str = "body-1",
    movement_rule: str = "walk",
    room_id: str | None = "room-1",
    position_x: bytes | None = None,
    position_y: bytes | None = None,
    position_z: bytes | None = None,
) -> tuple[object, ...]:
    return (
        "stream_tick",
        "node-1",
        body_id,
        movement_rule,
        _i(1) if position_x is None else position_x,
        _i(2) if position_y is None else position_y,
        _i(3) if position_z is None else position_z,
        room_id,
        1,
        1,
        1,
        1,
    )


TICK = _row()
FLOAT_TICK = _row(
    position_x=_f(1.0),
    position_y=_f(2.0),
    position_z=_f(3.0),
)
PARTIAL = _row(position_x=_f(1.0))
QUIET = _row(room_id=None)
OTHER = _row(body_id="body-2")
RUN = _row(movement_rule="run")

_COLUMNS = """
    kind, node_id, body_id, movement_rule,
    position_x, position_y, position_z, room_id,
    shared, once, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "room_id": "room-1",
        "body_id": "body-1",
        "movement_rule": "walk",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "once": True,
        "shared": True,
        "resolved": True,
    }
    fields.update(overrides)
    return live.store_stream_tick(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_tick'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_tick
            ORDER BY node_id, body_id, movement_rule,
                position_x, position_y, position_z, room_id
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
    original = live.check_stream_tick

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_tick = wrapped
    try:
        with pytest.raises(tick.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_tick = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_stream_tick

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_tick = wrapped
    try:
        return _save(conn)
    finally:
        live.check_stream_tick = original


def test_the_node_simulates_once_for_a_room() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_tick"
    assert created["stored"] is False
    assert created["shared"] is True
    assert created["once"] is True
    assert created["joins"] is False
    assert created["position_x"] == 1
    assert created["position_z"] == 3
    assert created["movement_rule"] == "walk"
    assert created["room_id"] == "room-1"
    assert "resolved" not in created
    assert "drawn_ahead" not in created
    assert "per_connection" not in created
    assert "pixels" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [TICK]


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
    other = _save(conn, body_id="body-2")
    assert whole["position_x"] == 1
    assert floated["position_x"] == 1.0
    assert floated["position_z"] == 3.0
    assert floated["shared"] is True
    assert floated["once"] is True
    assert partial["position_x"] == 1.0
    assert partial["position_y"] == 2
    assert other["body_id"] == "body-2"
    assert other["once"] is True
    assert _rows(conn) == [FLOAT_TICK, PARTIAL, TICK, OTHER]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    quiet = _save(conn, room_id=None)
    assert named["room_id"] == "room-1"
    assert quiet["room_id"] is None
    assert quiet["shared"] is True
    assert quiet["once"] is True
    assert quiet["stored"] is False
    again = _save(conn, room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [QUIET, TICK]


def test_another_movement_rule_is_another_row() -> None:
    conn = _private()
    walked = _save(conn)
    ran = _save(conn, movement_rule="run")
    assert walked["movement_rule"] == "walk"
    assert ran["movement_rule"] == "run"
    assert ran["once"] is True
    assert ran["stored"] is False
    again = _save(conn, movement_rule="run")
    assert again["stored"] is False
    assert _rows(conn) == [RUN, TICK]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"position_x": float("nan")}, "id_missing"),
        ({"position_y": float("inf")}, "id_missing"),
        ({"position_z": True}, "id_missing"),
        ({"position_x": "1"}, "id_missing"),
        ({"position_x": _Whole(1)}, "id_missing"),
        ({"position_x": None}, "id_missing"),
        ({"once": False}, "once_per_room"),
        ({"once": None}, "once_per_room"),
        ({"once": 1}, "once_per_room"),
        ({"shared": False}, "shared_tick"),
        ({"shared": None}, "shared_tick"),
        ({"shared": 1}, "shared_tick"),
        ({"resolved": False}, "not_resolved"),
        ({"resolved": None}, "not_resolved"),
        ({"resolved": 1}, "not_resolved"),
        ({"drawn_ahead": True}, "next_packet"),
        ({"drawn_ahead": "no"}, "next_packet"),
        ({"per_connection": True}, "once_per_room"),
        ({"per_connection": "no"}, "once_per_room"),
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
        ({"body_id": ""}, "id_missing"),
        ({"body_id": None}, "id_missing"),
        ({"body_id": _Text("body-1")}, "id_missing"),
        ({"movement_rule": ""}, "id_missing"),
        ({"movement_rule": None}, "id_missing"),
        ({"movement_rule": _Text("walk")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(tick.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(tick.ObservationError) as bad_store:
        live.store_stream_tick(
            None,
            node_id="node-1",
            room_id="room-1",
            body_id="body-1",
            movement_rule="tick-secret",
            position_x=1,
            position_y=2,
            position_z=3,
            once=True,
            shared=True,
            resolved=False,
            drawn_ahead=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [TICK]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [TICK]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [TICK]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [TICK]


def test_a_missing_shared_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["shared"]

    created = _with(conn, drop)
    assert "shared" not in created
    assert _rows(conn) == [TICK]


def test_a_missing_once_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["once"]

    created = _with(conn, drop)
    assert "once" not in created
    assert _rows(conn) == [TICK]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_rule"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_tick")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_node_id_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["node_id"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["node_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["node_id"] = _Text("node-1")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_body_id_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["body_id"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["body_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["body_id"] = _Text("body-1")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_movement_rule_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["movement_rule"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["movement_rule"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["movement_rule"] = _Text("walk")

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

    def named(result: dict[str, object]) -> None:
        result["position_x"] = "1"

    _mutate(conn, named)

    def flagged(result: dict[str, object]) -> None:
        result["position_y"] = True

    _mutate(conn, flagged)

    def infinite(result: dict[str, object]) -> None:
        result["position_z"] = float("nan")

    _mutate(conn, infinite)

    def missing(result: dict[str, object]) -> None:
        del result["position_x"]

    _mutate(conn, missing)
    assert _tables(conn) == []


def test_a_false_shared_is_history_rewrite() -> None:
    conn = _private()

    def flagged(result: dict[str, object]) -> None:
        result["shared"] = False

    _mutate(conn, flagged)

    def counted(result: dict[str, object]) -> None:
        result["shared"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_false_once_is_history_rewrite() -> None:
    conn = _private()

    def flagged(result: dict[str, object]) -> None:
        result["once"] = False

    _mutate(conn, flagged)

    def counted(result: dict[str, object]) -> None:
        result["once"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_resolved_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["resolved"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_resolved_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["resolved"] = None

    created = _with(conn, named)
    assert created["resolved"] is None
    assert _rows(conn) == [TICK]
    assert "resolved" not in repr(_rows(conn))


def test_a_planted_draw_ahead_is_history_rewrite() -> None:
    conn = _private()
    for field in ("drawn_ahead", "per_connection"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_draw_ahead_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["drawn_ahead"] = None
        result["per_connection"] = None

    created = _with(conn, named)
    assert created["drawn_ahead"] is None
    assert created["per_connection"] is None
    assert _rows(conn) == [TICK]
    assert "drawn_ahead" not in repr(_rows(conn))
    assert "per_connection" not in repr(_rows(conn))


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
    assert _rows(conn) == [TICK]
    assert "pixels" not in repr(_rows(conn))
    assert "skeleton" not in repr(_rows(conn))
    assert "camera" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("tick-unstored")

    created = _with(conn, named)
    assert created["stored"] == "tick-unstored"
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
    assert _rows(conn) == [TICK]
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
    assert _rows(conn) == [TICK]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_shared_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(TICK)
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_tick ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_once_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(TICK)
    planted[9] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_tick ({_COLUMNS})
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


def test_the_same_seven_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["shared"] is True
    assert again["once"] is True
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_tick SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_tick")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
