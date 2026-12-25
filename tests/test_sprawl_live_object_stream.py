"""An object-stream body is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_object_stream as live  # noqa: E402
import sprawl_object_stream as body  # noqa: E402


class _Text(str):
    pass


def _i(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _f(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


def _row(
    *,
    body_id: str = "body-1",
    position_x: bytes | None = None,
    position_y: bytes | None = None,
    position_z: bytes | None = None,
    facing: bytes | None = None,
    velocity_x: bytes | None = None,
    velocity_y: bytes | None = None,
    velocity_z: bytes | None = None,
    room_id: str | None = "room-1",
    movement_rule: str = "walk",
    blocking: int = 0,
    produced_by: str = "node",
) -> tuple[object, ...]:
    return (
        "object_stream_body",
        "node-1",
        body_id,
        _i(1) if position_x is None else position_x,
        _i(2) if position_y is None else position_y,
        _i(3) if position_z is None else position_z,
        _i(0) if facing is None else facing,
        _i(0) if velocity_x is None else velocity_x,
        _i(0) if velocity_y is None else velocity_y,
        _i(0) if velocity_z is None else velocity_z,
        room_id,
        movement_rule,
        blocking,
        produced_by,
        1,
        1,
    )


BODY = _row()
FLOAT_BODY = _row(
    position_x=_f(1.0),
    position_y=_f(2.0),
    position_z=_f(3.0),
    facing=_f(0.0),
    velocity_x=_f(0.0),
    velocity_y=_f(0.0),
    velocity_z=_f(0.0),
)
PARTIAL = _row(position_x=_f(1.0))
NULL_ROOM = _row(room_id=None)
OTHER_RULE = _row(movement_rule="glide")
BLOCK = _row(blocking=1)
OTHER_BODY = _row(body_id="body-2")

_COLUMNS = """
    kind, node_id, body_id,
    position_x, position_y, position_z, facing,
    velocity_x, velocity_y, velocity_z,
    room_id, movement_rule, blocking, produced_by,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "body_id": "body-1",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "facing": 0,
        "velocity_x": 0,
        "velocity_y": 0,
        "velocity_z": 0,
        "room_id": "room-1",
        "movement_rule": "walk",
        "resolved": True,
        "blocking": False,
    }
    fields.update(overrides)
    return live.store_object_stream_body(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_object_stream_body'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_object_stream_body
            ORDER BY node_id, body_id,
                position_x, position_y, position_z, facing,
                velocity_x, velocity_y, velocity_z,
                room_id, movement_rule, blocking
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
    original = live.check_object_stream_body

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_object_stream_body = wrapped
    try:
        with pytest.raises(body.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_object_stream_body = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_object_stream_body

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_object_stream_body = wrapped
    try:
        return _save(conn)
    finally:
        live.check_object_stream_body = original


def test_a_resolved_body_is_the_record() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "object_stream_body"
    assert created["stored"] is False
    assert created["produced_by"] == "node"
    assert created["blocking"] is False
    assert created["position_x"] == 1
    assert created["room_id"] == "room-1"
    assert created["movement_rule"] == "walk"
    assert created["joins"] is False
    assert "resolved" not in created
    assert "pixels" not in created
    assert "skeleton" not in created
    assert "camera" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [BODY]
    assert _tables(conn) == ["live_object_stream_body"]


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(
        conn,
        position_x=1.0,
        position_y=2.0,
        position_z=3.0,
        facing=0.0,
        velocity_x=0.0,
        velocity_y=0.0,
        velocity_z=0.0,
    )
    partial = _save(conn, position_x=1.0)
    quiet = _save(conn, room_id=None)
    glide = _save(conn, movement_rule="glide")
    wall = _save(conn, blocking=True)
    other = _save(conn, body_id="body-2")
    assert whole["position_x"] == 1
    assert floated["position_x"] == 1.0
    assert floated["facing"] == 0.0
    assert partial["position_x"] == 1.0
    assert quiet["room_id"] is None
    assert glide["movement_rule"] == "glide"
    assert wall["blocking"] is True
    assert other["body_id"] == "body-2"
    assert other["produced_by"] == "node"
    assert _rows(conn) == [
        FLOAT_BODY,
        PARTIAL,
        NULL_ROOM,
        OTHER_RULE,
        BODY,
        BLOCK,
        OTHER_BODY,
    ]


def test_a_fractional_position_stays_on_the_card() -> None:
    conn = _private()
    created = _save(conn, position_x=-1.5, velocity_z=0.25)
    assert created["position_x"] == -1.5
    assert created["velocity_z"] == 0.25
    assert created["stored"] is False
    assert _rows(conn) == [
        _row(position_x=_f(-1.5), velocity_z=_f(0.25))
    ]


def test_the_same_null_room_does_not_write_again() -> None:
    conn = _private()
    created = _save(conn, room_id=None)
    again = _save(conn, room_id=None)
    named = _save(conn, room_id="room-1")
    assert created["room_id"] is None
    assert again["stored"] is False
    assert named["room_id"] == "room-1"
    assert _rows(conn) == [NULL_ROOM, BODY]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"body_id": ""}, "id_missing"),
        ({"body_id": _Text("body-1")}, "id_missing"),
        ({"body_id": None}, "id_missing"),
        ({"movement_rule": ""}, "id_missing"),
        ({"movement_rule": _Text("walk")}, "id_missing"),
        ({"movement_rule": None}, "id_missing"),
        ({"position_x": True}, "id_missing"),
        ({"position_y": "2"}, "id_missing"),
        ({"position_z": None}, "id_missing"),
        ({"facing": float("nan")}, "id_missing"),
        ({"velocity_x": float("inf")}, "id_missing"),
        ({"velocity_y": float("-inf")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
        ({"produced_by": "client"}, "not_node"),
        ({"produced_by": ""}, "not_node"),
        ({"produced_by": None}, "not_node"),
        ({"resolved": False}, "not_resolved"),
        ({"resolved": 1}, "not_resolved"),
        ({"resolved": None}, "not_resolved"),
        ({"blocking": "yes"}, "bad_blocking"),
        ({"blocking": 1}, "bad_blocking"),
        ({"blocking": None}, "bad_blocking"),
        ({"joins": True}, "does_not_join"),
        ({"pixels": True}, "not_on_the_node"),
        ({"skeleton": True}, "not_on_the_node"),
        ({"camera": True}, "not_on_the_node"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(body.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(body.ObservationError) as bad_store:
        live.store_object_stream_body(
            None,
            node_id="node-1",
            body_id="body-1",
            position_x=1,
            position_y=2,
            position_z=3,
            facing=0,
            velocity_x=0,
            velocity_y=0,
            velocity_z=0,
            room_id="room-1",
            movement_rule="body-secret",
            resolved=False,
            pixels=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_string_subclass_producer_is_recorded_as_node() -> None:
    conn = _private()
    created = _save(conn, produced_by=_Text("node"))
    assert created["produced_by"] == "node"
    assert type(created["produced_by"]) is str
    assert _rows(conn) == [BODY]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [BODY]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [BODY]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [BODY]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [BODY]


def test_a_missing_producer_still_records_as_node() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["produced_by"]

    created = _with(conn, drop)
    assert "produced_by" not in created
    assert _rows(conn) == [BODY]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_smelt"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("object_stream_body")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "body_id", "movement_rule"):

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


def test_a_measure_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["position_x"]

    _mutate(conn, missing)

    def named(result: dict[str, object]) -> None:
        result["facing"] = "0"

    _mutate(conn, named)

    def flagged(result: dict[str, object]) -> None:
        result["velocity_z"] = True

    _mutate(conn, flagged)

    def infinite(result: dict[str, object]) -> None:
        result["position_y"] = float("nan")

    _mutate(conn, infinite)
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
    assert _tables(conn) == []


def test_a_bad_blocking_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["blocking"]

    _mutate(conn, missing)

    def counted(result: dict[str, object]) -> None:
        result["blocking"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_bad_producer_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["produced_by"] = "client"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["produced_by"] = _Text("node")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["produced_by"] = 1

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
    assert _rows(conn) == [BODY]
    assert "resolved" not in repr(_rows(conn))


def test_a_planted_pixel_is_history_rewrite() -> None:
    conn = _private()
    for field in ("pixels", "skeleton", "camera"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = False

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
    assert _rows(conn) == [BODY]
    assert "pixels" not in repr(_rows(conn))
    assert "skeleton" not in repr(_rows(conn))
    assert "camera" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("body-unstored")

    created = _with(conn, named)
    assert created["stored"] == "body-unstored"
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
    assert _rows(conn) == [BODY]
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
    assert _rows(conn) == [BODY]
    assert "stores" not in repr(_rows(conn))


def test_a_different_producer_for_the_same_twelve_is_history_rewrite() -> None:
    conn = _private()
    planted = list(BODY)
    planted[13] = "client"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_object_stream_body ({_COLUMNS})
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


def test_the_same_twelve_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["produced_by"] == "node"
    assert again["blocking"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_object_stream_body SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_object_stream_body")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
