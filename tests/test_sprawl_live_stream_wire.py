"""A positions wire is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_wire as live  # noqa: E402
import sprawl_stream_wire as wire  # noqa: E402


class _Text(str):
    pass


def _i(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _f(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


def _row(
    *,
    room_id: str | None = "room-1",
    x: bytes | None = None,
    y: bytes | None = None,
    z: bytes | None = None,
    vx: bytes | None = None,
    vy: bytes | None = None,
    vz: bytes | None = None,
    mode: str = "walk",
    still: int = 0,
    derived: int = 1,
) -> tuple[object, ...]:
    return (
        "stream_wire",
        "node-1",
        "participant",
        "body-1",
        room_id,
        _f(1.0) if x is None else x,
        _f(2.0) if y is None else y,
        _f(3.0) if z is None else z,
        _f(0.5) if vx is None else vx,
        _f(0.0) if vy is None else vy,
        _f(0.0) if vz is None else vz,
        mode,
        still,
        derived,
        0,
        0,
        0,
        0,
        1,
        1,
    )


MOVING = _row()
STILL = _row(
    room_id=None,
    x=_i(0),
    y=_i(0),
    z=_i(0),
    vx=_i(0),
    vy=_i(0),
    vz=_i(0),
    mode="run",
    still=1,
    derived=0,
)
WHOLE = _row(
    x=_i(1),
    y=_i(2),
    z=_i(3),
    vx=_i(1),
    vy=_i(0),
    vz=_i(0),
)

_COLUMNS = """
    kind, node_id, entity_kind, entity_id, room_id,
    x, y, z, vx, vy, vz, movement_mode, still, heading_derived,
    on_the_row, heading_on_wire, look_on_wire, reads_stored_pose,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "entity_kind": "participant",
        "entity_id": "body-1",
        "room_id": "room-1",
        "x": 1.0,
        "y": 2.0,
        "z": 3.0,
        "vx": 0.5,
        "vy": 0.0,
        "vz": 0.0,
        "movement_mode": "walk",
        "heading_derived": True,
    }
    fields.update(overrides)
    return live.store_stream_wire(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_wire'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_wire
            ORDER BY
                node_id,
                entity_kind,
                entity_id,
                room_id,
                movement_mode,
                heading_derived,
                x,
                y,
                z,
                vx,
                vy,
                vz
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
    original = live.check_stream_wire

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_wire = wrapped
    try:
        with pytest.raises(wire.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_wire = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_stream_wire

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_wire = wrapped
    try:
        return _save(conn)
    finally:
        live.check_stream_wire = original


def test_a_moving_row_is_stored_once_and_not_the_pose() -> None:
    conn = _private()
    created = _save(conn, room_id=" room-1 ")
    assert created["kind"] == "stream_wire"
    assert created["stored"] is False
    assert created["still"] is False
    assert created["heading_derived"] is True
    assert created["room_id"] == " room-1 "
    assert "yaw" not in repr(created)
    again = _save(conn, room_id=" room-1 ")
    assert again["entity_id"] == "body-1"
    plain = _save(conn)
    assert plain["heading_on_wire"] is False
    bare = _save(conn, heading_derived=False)
    assert bare["heading_derived"] is False
    assert _rows(conn) == [
        _row(room_id=" room-1 "),
        _row(derived=0),
        MOVING,
    ]


def test_a_still_body_keeps_a_null_room_and_an_int_is_not_a_float() -> None:
    conn = _private()
    still = _save(
        conn,
        room_id=None,
        x=0,
        y=0,
        z=0,
        vx=0,
        vy=0,
        vz=0,
        movement_mode="run",
        heading_derived=False,
    )
    assert still["still"] is True
    assert still["room_id"] is None
    whole = _save(
        conn,
        x=1,
        y=2,
        z=3,
        vx=1,
        vy=0,
        vz=0,
        heading_derived=True,
    )
    assert whole["x"] == 1
    assert whole["stored"] is False
    assert _rows(conn) == [STILL, WHOLE]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"movement_mode": "idle"}, "no_idle"),
        ({"on_the_row": True}, "not_on_the_row"),
        ({"carries_yaw": True}, "not_on_the_wire"),
        ({"heading_derived": True, "vx": 0, "vy": 0, "vz": 0}, "no_heading"),
        ({"reads_stored_pose": True}, "not_stored"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"x": True}, "id_missing"),
        ({}, "bad_store"),
    )
    for overrides, code in refusals:
        with pytest.raises(wire.ObservationError) as caught:
            if overrides == {}:
                live.store_stream_wire(None, **{
                    "node_id": "node-1",
                    "entity_kind": "participant",
                    "entity_id": "body-1",
                    "room_id": "room-1",
                    "x": 1,
                    "y": 2,
                    "z": 3,
                    "vx": 1,
                    "vy": 0,
                    "vz": 0,
                    "movement_mode": "idle",
                })
            else:
                _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [MOVING]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [MOVING]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_pull"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_wire")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("wire-unstored")

    created = _with(conn, named)
    assert created["stored"] == "wire-unstored"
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
    assert _rows(conn) == [MOVING]
    assert "closed" not in repr(_rows(conn))


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_different_still_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["still"] = True

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_a_false_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["readable"] = False

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_wire SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_wire")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before


def test_a_pose_word_stays_off_the_row() -> None:
    conn = _private()
    _save(conn)
    dumped = "\n".join(conn.iterdump())
    assert "yaw" not in dumped
    assert "pitch" not in dumped
    assert "idle" not in dumped
