"""A stream reach is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_reach as live  # noqa: E402
import sprawl_stream_reach as reach  # noqa: E402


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
    room_id: str | None = "room-1",
    stand_x: bytes | None = None,
    stand_y: bytes | None = None,
    stand_z: bytes | None = None,
    visual_meters: bytes | None = None,
    hearing_meters: bytes | None = None,
    gravity: bytes | None = None,
    speed_meters: bytes | None = None,
    per_connection: int = 1,
    physics_shared: int = 1,
    writes_position: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_reach",
        "node-1",
        connection_id,
        room_id,
        _i(0) if stand_x is None else stand_x,
        _i(0) if stand_y is None else stand_y,
        _i(0) if stand_z is None else stand_z,
        _i(10) if visual_meters is None else visual_meters,
        _i(8) if hearing_meters is None else hearing_meters,
        _i(-1) if gravity is None else gravity,
        _i(2) if speed_meters is None else speed_meters,
        per_connection,
        physics_shared,
        writes_position,
        1,
        1,
    )


REACH = _row()
FLOAT_VISUAL = _row(visual_meters=_f(10.0))
FLOAT_STAND = _row(stand_x=_f(0.0))
FLOAT_HEARING = _row(hearing_meters=_f(8.0))
FLOAT_GRAVITY = _row(gravity=_f(-1.0))
FLOAT_SPEED = _row(speed_meters=_f(2.0))
ZERO_VISUAL = _row(visual_meters=_i(0))
ZERO_HEARING = _row(hearing_meters=_i(0))
ZERO_SPEED = _row(speed_meters=_i(0))
ZERO_GRAVITY = _row(gravity=_i(0))
LEFT = _row(stand_x=_i(-3))
DEEP = _row(gravity=_i(-9))
QUIET = _row(room_id=None)
OTHER = _row(connection_id="connection-2")

_COLUMNS = """
    kind, node_id, connection_id, room_id,
    stand_x, stand_y, stand_z,
    visual_meters, hearing_meters, gravity, speed_meters,
    per_connection, physics_shared, writes_position,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "connection_id": "connection-1",
        "room_id": "room-1",
        "stand_x": 0,
        "stand_y": 0,
        "stand_z": 0,
        "visual_meters": 10,
        "hearing_meters": 8,
        "gravity": -1,
        "speed_meters": 2,
    }
    fields.update(overrides)
    return live.store_stream_reach(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_reach'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_reach
            ORDER BY node_id, connection_id, room_id,
                stand_x, stand_y, stand_z,
                visual_meters, hearing_meters, gravity, speed_meters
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
    original = live.check_stream_reach

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_reach = wrapped
    try:
        with pytest.raises(reach.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_reach = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_stream_reach

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_reach = wrapped
    try:
        return _save(conn)
    finally:
        live.check_stream_reach = original


def test_range_stays_with_the_connection() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_reach"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["writes_position"] is False
    assert created["per_connection"] is True
    assert created["physics_shared"] is True
    assert created["visual_meters"] == 10
    assert created["hearing_meters"] == 8
    assert created["gravity"] == -1
    assert created["speed_meters"] == 2
    assert created["stand_x"] == 0
    assert created["stand_y"] == 0
    assert created["stand_z"] == 0
    assert created["room_id"] == "room-1"
    assert created["connection_id"] == "connection-1"
    assert "shared_range" not in created
    assert "physics_per_connection" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert again["per_connection"] is True
    assert _rows(conn) == [REACH]


def test_an_int_and_the_same_float_visual_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(conn, visual_meters=10.0)
    other = _save(conn, connection_id="connection-2")
    assert whole["visual_meters"] == 10
    assert floated["visual_meters"] == 10.0
    assert floated["per_connection"] is True
    assert other["connection_id"] == "connection-2"
    assert other["physics_shared"] is True
    assert _rows(conn) == [FLOAT_VISUAL, REACH, OTHER]


def test_an_int_and_the_same_float_stand_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(conn, stand_x=0.0)
    assert whole["stand_x"] == 0
    assert floated["stand_x"] == 0.0
    assert floated["writes_position"] is False
    assert _rows(conn) == [FLOAT_STAND, REACH]


def test_an_int_and_the_same_float_hearing_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(conn, hearing_meters=8.0)
    assert whole["hearing_meters"] == 8
    assert floated["hearing_meters"] == 8.0
    assert _rows(conn) == [FLOAT_HEARING, REACH]


def test_an_int_and_the_same_float_gravity_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(conn, gravity=-1.0)
    assert whole["gravity"] == -1
    assert floated["gravity"] == -1.0
    assert floated["physics_shared"] is True
    assert _rows(conn) == [FLOAT_GRAVITY, REACH]


def test_an_int_and_the_same_float_speed_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(conn, speed_meters=2.0)
    assert whole["speed_meters"] == 2
    assert floated["speed_meters"] == 2.0
    assert _rows(conn) == [FLOAT_SPEED, REACH]


def test_zero_is_a_row() -> None:
    conn = _private()
    visual = _save(conn, visual_meters=0)
    hearing = _save(conn, hearing_meters=0)
    speed = _save(conn, speed_meters=0)
    pull = _save(conn, gravity=0)
    assert visual["visual_meters"] == 0
    assert hearing["hearing_meters"] == 0
    assert speed["speed_meters"] == 0
    assert pull["gravity"] == 0
    assert pull["physics_shared"] is True
    assert _rows(conn) == [
        ZERO_VISUAL,
        ZERO_HEARING,
        ZERO_SPEED,
        ZERO_GRAVITY,
    ]


def test_a_negative_stand_is_a_row() -> None:
    conn = _private()
    left = _save(conn, stand_x=-3)
    assert left["stand_x"] == -3
    assert left["writes_position"] is False
    again = _save(conn, stand_x=-3)
    assert again["stored"] is False
    assert _rows(conn) == [LEFT]


def test_a_negative_gravity_is_a_row() -> None:
    conn = _private()
    deep = _save(conn, gravity=-9)
    assert deep["gravity"] == -9
    assert deep["physics_shared"] is True
    again = _save(conn, gravity=-9)
    assert again["stored"] is False
    assert _rows(conn) == [DEEP]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    quiet = _save(conn, room_id=None)
    assert named["room_id"] == "room-1"
    assert quiet["room_id"] is None
    assert quiet["per_connection"] is True
    again = _save(conn, room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [QUIET, REACH]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"stand_x": float("nan")}, "id_missing"),
        ({"stand_y": float("inf")}, "id_missing"),
        ({"stand_z": True}, "id_missing"),
        ({"stand_x": "0"}, "id_missing"),
        ({"stand_y": _Whole(0)}, "id_missing"),
        ({"stand_z": None}, "id_missing"),
        ({"stand_x": float("-inf")}, "id_missing"),
        ({"visual_meters": -1}, "id_missing"),
        ({"visual_meters": -0.1}, "id_missing"),
        ({"visual_meters": True}, "id_missing"),
        ({"visual_meters": "10"}, "id_missing"),
        ({"visual_meters": _Whole(10)}, "id_missing"),
        ({"visual_meters": None}, "id_missing"),
        ({"visual_meters": float("nan")}, "id_missing"),
        ({"hearing_meters": -1}, "id_missing"),
        ({"hearing_meters": True}, "id_missing"),
        ({"speed_meters": -1}, "id_missing"),
        ({"speed_meters": float("nan")}, "id_missing"),
        ({"gravity": True}, "id_missing"),
        ({"gravity": "1"}, "id_missing"),
        ({"gravity": None}, "id_missing"),
        ({"gravity": float("nan")}, "id_missing"),
        ({"per_connection": False}, "per_connection"),
        ({"per_connection": None}, "per_connection"),
        ({"per_connection": 1}, "per_connection"),
        ({"shared_range": True}, "per_connection"),
        ({"shared_range": None}, "per_connection"),
        ({"shared_range": 1}, "per_connection"),
        ({"shared_range": "no"}, "per_connection"),
        ({"physics_shared": False}, "physics_once"),
        ({"physics_shared": None}, "physics_once"),
        ({"physics_shared": 1}, "physics_once"),
        ({"physics_per_connection": True}, "physics_once"),
        ({"physics_per_connection": None}, "physics_once"),
        ({"physics_per_connection": 1}, "physics_once"),
        ({"writes_position": True}, "does_not_write"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"connection_id": ""}, "id_missing"),
        ({"connection_id": None}, "id_missing"),
        ({"connection_id": _Text("connection-1")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(reach.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(reach.ObservationError) as bad_store:
        live.store_stream_reach(
            None,
            node_id="node-1",
            connection_id="reach-secret",
            room_id="room-1",
            stand_x=0,
            stand_y=0,
            stand_z=0,
            visual_meters=10,
            hearing_meters=8,
            gravity=-1,
            speed_meters=2,
            shared_range=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [REACH]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [REACH]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [REACH]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [REACH]


def test_a_missing_per_connection_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["per_connection"]

    created = _with(conn, drop)
    assert "per_connection" not in created
    assert _rows(conn) == [REACH]


def test_a_missing_physics_shared_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["physics_shared"]

    created = _with(conn, drop)
    assert "physics_shared" not in created
    assert _rows(conn) == [REACH]


def test_a_missing_writes_position_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["writes_position"]

    created = _with(conn, drop)
    assert "writes_position" not in created
    assert _rows(conn) == [REACH]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_grant"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_reach")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "connection_id"):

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


def test_a_stand_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()
    for field in ("stand_x", "stand_y", "stand_z"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = "0"

        _mutate(conn, named)

        def flagged(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, flagged)

        def empty(result: dict[str, object], name: str = field) -> None:
            result[name] = None

        _mutate(conn, empty)

        def infinite(result: dict[str, object], name: str = field) -> None:
            result[name] = float("nan")

        _mutate(conn, infinite)
    assert _tables(conn) == []


def test_a_span_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()
    for field in ("visual_meters", "hearing_meters", "speed_meters"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = "10"

        _mutate(conn, named)

        def flagged(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, flagged)

        def empty(result: dict[str, object], name: str = field) -> None:
            result[name] = None

        _mutate(conn, empty)

        def infinite(result: dict[str, object], name: str = field) -> None:
            result[name] = float("nan")

        _mutate(conn, infinite)

        def negative(result: dict[str, object], name: str = field) -> None:
            result[name] = -1

        _mutate(conn, negative)

        def dipped(result: dict[str, object], name: str = field) -> None:
            result[name] = -0.1

        _mutate(conn, dipped)
    assert _tables(conn) == []


def test_a_gravity_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["gravity"]

    _mutate(conn, missing)

    def named(result: dict[str, object]) -> None:
        result["gravity"] = "-1"

    _mutate(conn, named)

    def flagged(result: dict[str, object]) -> None:
        result["gravity"] = True

    _mutate(conn, flagged)

    def empty(result: dict[str, object]) -> None:
        result["gravity"] = None

    _mutate(conn, empty)

    def infinite(result: dict[str, object]) -> None:
        result["gravity"] = float("nan")

    _mutate(conn, infinite)
    assert _tables(conn) == []


def test_a_false_per_connection_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["per_connection"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["per_connection"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_false_physics_shared_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["physics_shared"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["physics_shared"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_writes_position_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_position"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["writes_position"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_shared_range_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["shared_range"] = False

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_shared_range_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["shared_range"] = None

    created = _with(conn, named)
    assert created["shared_range"] is None
    assert _rows(conn) == [REACH]
    assert "shared_range" not in repr(_rows(conn))


def test_a_planted_physics_per_connection_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["physics_per_connection"] = False

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_physics_per_connection_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["physics_per_connection"] = None

    created = _with(conn, named)
    assert created["physics_per_connection"] is None
    assert _rows(conn) == [REACH]
    assert "physics_per_connection" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("reach-unstored")

    created = _with(conn, named)
    assert created["stored"] == "reach-unstored"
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
    assert _rows(conn) == [REACH]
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
    assert _rows(conn) == [REACH]
    assert "stores" not in repr(_rows(conn))


def test_a_different_fixed_bit_is_history_rewrite() -> None:
    conn = _private()
    planted = list(REACH)
    planted[11] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_reach ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_physics_shared_is_history_rewrite() -> None:
    conn = _private()
    planted = list(REACH)
    planted[12] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_reach ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_writes_position_is_history_rewrite() -> None:
    conn = _private()
    planted = list(REACH)
    planted[13] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_reach ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def test_the_same_ten_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["per_connection"] is True
    assert again["physics_shared"] is True
    assert again["writes_position"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_reach SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_reach")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
