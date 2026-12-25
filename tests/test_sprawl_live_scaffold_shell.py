"""A scaffold shell is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_shell as live  # noqa: E402
import sprawl_scaffold_shell as shell  # noqa: E402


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
    room_id: str = "room-1",
    min_x: bytes | None = None,
    min_y: bytes | None = None,
    min_z: bytes | None = None,
    max_x: bytes | None = None,
    max_y: bytes | None = None,
    max_z: bytes | None = None,
) -> tuple[object, ...]:
    return (
        "scaffold_shell",
        "node-1",
        room_id,
        _i(0) if min_x is None else min_x,
        _i(0) if min_y is None else min_y,
        _i(0) if min_z is None else min_z,
        _i(10) if max_x is None else max_x,
        _i(8) if max_y is None else max_y,
        _i(12) if max_z is None else max_z,
        0,
        0,
        0,
        1,
        1,
    )


BOX = _row()
FLOAT_BOX = _row(
    min_x=_f(0.0),
    min_y=_f(0.0),
    min_z=_f(0.0),
    max_x=_f(10.0),
    max_y=_f(8.0),
    max_z=_f(12.0),
)
PARTIAL = _row(max_x=_f(10.0))
TALL = _row(max_z=_i(13))
OTHER = _row(room_id="room-2")

_COLUMNS = """
    kind, node_id, room_id, min_x, min_y, min_z, max_x, max_y, max_z,
    extrudes, mesh, planes, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "room_id": "room-1",
        "min_x": 0,
        "min_y": 0,
        "min_z": 0,
        "max_x": 10,
        "max_y": 8,
        "max_z": 12,
    }
    fields.update(overrides)
    return live.store_scaffold_shell(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_shell'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_shell
            ORDER BY node_id, room_id, min_x, min_y, min_z,
                max_x, max_y, max_z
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
    original = live.check_scaffold_shell

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_shell = wrapped
    try:
        with pytest.raises(shell.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_shell = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_shell

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_shell = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_shell = original


def test_a_box_is_the_room_shell() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_shell"
    assert created["stored"] is False
    assert created["extrudes"] is False
    assert created["mesh"] is False
    assert created["planes"] is False
    assert created["joins"] is False
    assert created["min_x"] == 0
    assert created["max_z"] == 12
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [BOX]


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(
        conn,
        min_x=0.0,
        min_y=0.0,
        min_z=0.0,
        max_x=10.0,
        max_y=8.0,
        max_z=12.0,
    )
    partial = _save(conn, max_x=10.0)
    tall = _save(conn, max_z=13)
    other = _save(conn, room_id="room-2")
    assert whole["min_x"] == 0
    assert floated["min_x"] == 0.0
    assert floated["max_x"] == 10.0
    assert partial["max_x"] == 10.0
    assert tall["max_z"] == 13
    assert other["room_id"] == "room-2"
    assert other["extrudes"] is False
    assert _rows(conn) == [FLOAT_BOX, PARTIAL, BOX, TALL, OTHER]


def test_a_fractional_box_stays_on_the_card() -> None:
    conn = _private()
    created = _save(conn, min_x=-1.5, max_x=2.5)
    assert created["min_x"] == -1.5
    assert created["max_x"] == 2.5
    assert created["extrudes"] is False
    assert created["stored"] is False
    assert _rows(conn) == [_row(min_x=_f(-1.5), max_x=_f(2.5))]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"min_x": 10}, "not_a_box"),
        ({"max_y": 0}, "not_a_box"),
        ({"min_z": 12}, "not_a_box"),
        ({"max_z": -1}, "not_a_box"),
        ({"min_x": float("nan")}, "bad_bounds"),
        ({"max_x": float("inf")}, "bad_bounds"),
        ({"min_x": None}, "bad_bounds"),
        ({"min_x": True}, "bad_bounds"),
        ({"min_x": _Whole(0)}, "bad_bounds"),
        ({"max_z": "12"}, "bad_bounds"),
        ({"thickness": 0.2}, "not_on_the_card"),
        ({"frame_rate": 120}, "not_on_the_card"),
        ({"mesh": True}, "not_on_the_card"),
        ({"mesh": 1}, "not_on_the_card"),
        ({"planes": True}, "not_on_the_card"),
        ({"planes": 1}, "not_on_the_card"),
        ({"extrudes": True}, "does_not_extrude"),
        ({"extrudes": 1}, "does_not_extrude"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(shell.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(shell.ObservationError) as bad_store:
        live.store_scaffold_shell(
            None,
            node_id="node-1",
            room_id="room-1",
            min_x=0,
            min_y=0,
            min_z=0,
            max_x=10,
            max_y=8,
            max_z=12,
            extrudes=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [BOX]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [BOX]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [BOX]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [BOX]


def test_a_missing_paint_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["extrudes"]
        del result["mesh"]
        del result["planes"]

    created = _with(conn, drop)
    assert "extrudes" not in created
    assert "mesh" not in created
    assert _rows(conn) == [BOX]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_provenance"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_shell")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bound_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["min_x"] = "0"

    _mutate(conn, named)

    def flagged(result: dict[str, object]) -> None:
        result["max_x"] = True

    _mutate(conn, flagged)
    assert _tables(conn) == []


def test_a_mesh_on_the_card_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["mesh"] = True

    _mutate(conn, named)

    def planes(result: dict[str, object]) -> None:
        result["planes"] = True

    _mutate(conn, planes)
    assert _tables(conn) == []


def test_an_extrude_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["extrudes"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_thickness_on_the_card_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["thickness"] = 0.2

    _mutate(conn, named)

    def rated(result: dict[str, object]) -> None:
        result["frame_rate"] = 120

    _mutate(conn, rated)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("shell-unstored")

    created = _with(conn, named)
    assert created["stored"] == "shell-unstored"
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
    assert _rows(conn) == [BOX]
    assert "closed" not in repr(_rows(conn))


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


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
    assert _rows(conn) == [BOX]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_mesh_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(BOX)
    planted[10] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_shell ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn, max_x=10.0)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, max_x=10.0)
    assert again["stored"] is False
    assert again["max_x"] == 10.0
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_shell SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_shell")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
