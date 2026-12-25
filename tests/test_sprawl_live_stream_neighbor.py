"""A stream neighbor is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_neighbor as live  # noqa: E402
import sprawl_stream_neighbor as neighbor  # noqa: E402


class _Text(str):
    pass


def _pack_int(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _pack_float(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


def _row(
    *,
    node_id: str = "node-1",
    viewer_id: str = "viewer-1",
    body_id: str = "body-1",
    viewer_room_id: str = "room-port",
    body_room_id: str = "room-zero",
    viewer_gravity: bytes | None = None,
    body_gravity: bytes | None = None,
    viewer_speed: bytes | None = None,
    body_speed: bytes | None = None,
    viewer_rule: str = "walk",
    body_rule: str = "drift",
    next_rule: str = "drift",
) -> tuple[object, ...]:
    return (
        "stream_neighbor",
        node_id,
        viewer_id,
        body_id,
        viewer_room_id,
        body_room_id,
        _pack_int(1) if viewer_gravity is None else viewer_gravity,
        _pack_int(0) if body_gravity is None else body_gravity,
        _pack_int(2) if viewer_speed is None else viewer_speed,
        _pack_int(4) if body_speed is None else body_speed,
        viewer_rule,
        body_rule,
        next_rule,
        0,
        0,
        0,
        1,
        1,
    )


NEAR = _row()
FLOAT_PULL = _row(viewer_gravity=_pack_float(1.0))
NEGATIVE = _row(body_gravity=_pack_int(-1))
ZERO_PULL = _row(viewer_gravity=_pack_int(0))
ZERO_SPEED = _row(body_speed=_pack_int(0))
FLOAT_SPEED = _row(body_speed=_pack_float(4.0))
OTHER_BODY = _row(body_id="body-2")
OTHER_VIEWER = _row(viewer_id="viewer-2")
OTHER_NODE = _row(node_id="node-2")
OTHER_RULE = _row(body_rule="float", next_rule="float")

_COLUMNS = """
    kind, node_id, viewer_id, body_id, viewer_room_id, body_room_id,
    viewer_gravity, body_gravity, viewer_speed, body_speed,
    viewer_rule, body_rule, next_rule,
    shared_gravity, simulates, grants_room,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "body_id": "body-1",
        "viewer_room_id": "room-port",
        "body_room_id": "room-zero",
        "viewer_gravity": 1,
        "body_gravity": 0,
        "viewer_speed": 2,
        "body_speed": 4,
        "viewer_rule": "walk",
        "body_rule": "drift",
        "next_rule": "drift",
        "line_open": True,
    }
    fields.update(overrides)
    return live.store_stream_neighbor(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_neighbor'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_neighbor
            ORDER BY node_id, viewer_id, body_id, viewer_room_id,
                body_room_id, viewer_gravity, body_gravity,
                viewer_speed, body_speed, viewer_rule, body_rule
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


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_stream_neighbor

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_neighbor = wrapped
    try:
        with pytest.raises(neighbor.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_neighbor = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_neighbor

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_neighbor = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_neighbor = original


def test_two_rooms_keep_their_own_physics() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_neighbor"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["grants_room"] is False
    assert created["simulates"] is False
    assert created["shared_gravity"] is False
    assert created["viewer_gravity"] == 1
    assert type(created["viewer_gravity"]) is int
    assert created["body_gravity"] == 0
    assert created["viewer_speed"] == 2
    assert created["body_speed"] == 4
    assert created["viewer_rule"] == "walk"
    assert created["body_rule"] == "drift"
    assert created["next_rule"] == "drift"
    assert type(created["next_rule"]) is str
    assert created["viewer_room_id"] == "room-port"
    assert created["body_room_id"] == "room-zero"
    again = _save(conn)
    assert again["stored"] is False
    assert again["next_rule"] == "drift"
    assert _rows(conn) == [NEAR]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_neighbor)")
    ]
    assert names == [
        "kind",
        "node_id",
        "viewer_id",
        "body_id",
        "viewer_room_id",
        "body_room_id",
        "viewer_gravity",
        "body_gravity",
        "viewer_speed",
        "body_speed",
        "viewer_rule",
        "body_rule",
        "next_rule",
        "shared_gravity",
        "simulates",
        "grants_room",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names
    assert "line_open" not in names


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn, viewer_gravity=1)
    frac = _save(conn, viewer_gravity=1.0)
    assert whole["viewer_gravity"] == 1
    assert type(whole["viewer_gravity"]) is int
    assert frac["viewer_gravity"] == 1.0
    assert type(frac["viewer_gravity"]) is float
    assert frac["stored"] is False
    again = _save(conn, viewer_gravity=1.0)
    assert again["stored"] is False
    assert _rows(conn) == [FLOAT_PULL, NEAR]
    speed = _save(conn, body_speed=4.0)
    assert speed["body_speed"] == 4.0
    assert type(speed["body_speed"]) is float
    assert _rows(conn) == [FLOAT_PULL, FLOAT_SPEED, NEAR]


def test_a_negative_gravity_and_zero_are_rows() -> None:
    conn = _private()
    created = _save(conn, body_gravity=-1, viewer_gravity=0, body_speed=0)
    assert created["body_gravity"] == -1
    assert type(created["body_gravity"]) is int
    assert created["viewer_gravity"] == 0
    assert created["body_speed"] == 0
    assert created["next_rule"] == "drift"
    assert created["stored"] is False
    again = _save(conn, body_gravity=-1, viewer_gravity=0, body_speed=0)
    assert again["stored"] is False
    quiet = _row(
        viewer_gravity=_pack_int(0),
        body_gravity=_pack_int(-1),
        body_speed=_pack_int(0),
    )
    assert _rows(conn) == [quiet]
    opened = _save(conn, viewer_gravity=0)
    assert opened["body_gravity"] == 0
    assert opened["body_speed"] == 4
    assert _rows(conn) == [
        quiet,
        _row(viewer_gravity=_pack_int(0)),
    ]


def test_another_viewer_body_node_and_rule_are_other_rows() -> None:
    conn = _private()
    first = _save(conn)
    viewer = _save(conn, viewer_id="viewer-2")
    body = _save(conn, body_id="body-2")
    node = _save(conn, node_id="node-2")
    rule = _save(conn, body_rule="float", next_rule="float")
    assert first["body_id"] == "body-1"
    assert viewer["viewer_id"] == "viewer-2"
    assert body["body_id"] == "body-2"
    assert node["node_id"] == "node-2"
    assert rule["body_rule"] == "float"
    assert rule["next_rule"] == "float"
    assert rule["stored"] is False
    assert _rows(conn) == [
        NEAR,
        OTHER_RULE,
        OTHER_BODY,
        OTHER_VIEWER,
        OTHER_NODE,
    ]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert created["grants_room"] is False
    assert _rows(conn) == [NEAR]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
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
        ({"viewer_room_id": None}, "id_missing"),
        ({"viewer_room_id": _Text("room-port")}, "id_missing"),
        ({"body_room_id": ""}, "id_missing"),
        ({"body_room_id": None}, "id_missing"),
        ({"body_room_id": _Text("room-zero")}, "id_missing"),
        ({"body_room_id": "room-port"}, "same_room"),
        ({"viewer_gravity": True}, "id_missing"),
        ({"viewer_gravity": None}, "id_missing"),
        ({"viewer_gravity": "1"}, "id_missing"),
        ({"viewer_gravity": float("nan")}, "id_missing"),
        ({"viewer_gravity": float("inf")}, "id_missing"),
        ({"body_gravity": True}, "id_missing"),
        ({"viewer_speed": -1}, "id_missing"),
        ({"viewer_speed": -0.1}, "id_missing"),
        ({"viewer_speed": True}, "id_missing"),
        ({"viewer_speed": float("nan")}, "id_missing"),
        ({"body_speed": -1}, "id_missing"),
        ({"viewer_rule": ""}, "id_missing"),
        ({"viewer_rule": None}, "id_missing"),
        ({"viewer_rule": _Text("walk")}, "id_missing"),
        ({"body_rule": ""}, "id_missing"),
        ({"body_rule": _Text("drift")}, "id_missing"),
        ({"next_rule": "walk"}, "own_physics"),
        ({"next_rule": ""}, "id_missing"),
        ({"next_rule": None}, "id_missing"),
        ({"next_rule": _Text("drift")}, "id_missing"),
        ({"line_open": False}, "line_closed"),
        ({"line_open": None}, "bad_line"),
        ({"line_open": 1}, "bad_line"),
        ({"shared_gravity": True}, "own_physics"),
        ({"shared_gravity": 0}, "own_physics"),
        ({"shared_gravity": None}, "own_physics"),
        ({"simulates": True}, "does_not_simulate"),
        ({"simulates": 1}, "does_not_simulate"),
        ({"simulates": None}, "does_not_simulate"),
        ({"grants_room": True}, "does_not_grant"),
        ({"grants_room": 1}, "does_not_grant"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(neighbor.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(neighbor.ObservationError) as bad_store:
        live.store_stream_neighbor(
            None,
            node_id="node-1",
            viewer_id="neighbor-secret",
            body_id="body-1",
            viewer_room_id="room-port",
            body_room_id="room-zero",
            viewer_gravity=1,
            body_gravity=0,
            viewer_speed=2,
            body_speed=4,
            viewer_rule="walk",
            body_rule="drift",
            next_rule="drift",
            line_open=False,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [NEAR]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [NEAR]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [NEAR]


def test_a_missing_next_rule_records_the_body_rule() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["next_rule"]

    created = _with(conn, drop)
    assert "next_rule" not in created
    assert created["body_rule"] == "drift"
    assert _rows(conn) == [NEAR]


def test_a_missing_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["shared_gravity"]
        del result["simulates"]
        del result["grants_room"]

    created = _with(conn, drop)
    assert "shared_gravity" not in created
    assert "simulates" not in created
    assert "grants_room" not in created
    assert _rows(conn) == [NEAR]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_view"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_neighbor")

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
            result[name] = _Text("room-port")

        _mutate(conn, subclass)

    def same(result: dict[str, object]) -> None:
        result["body_room_id"] = result["viewer_room_id"]

    _mutate(conn, same)
    assert _tables(conn) == []


def test_a_bad_gravity_is_history_rewrite() -> None:
    conn = _private()
    for field in ("viewer_gravity", "body_gravity"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def boolean(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, boolean)

        def infinite(result: dict[str, object], name: str = field) -> None:
            result[name] = float("nan")

        _mutate(conn, infinite)
    assert _tables(conn) == []


def test_a_negative_speed_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["body_speed"] = -1

    _mutate(conn, named)

    def frac(result: dict[str, object]) -> None:
        result["viewer_speed"] = -0.1

    _mutate(conn, frac)

    def missing(result: dict[str, object]) -> None:
        del result["body_speed"]

    _mutate(conn, missing)
    assert _tables(conn) == []


def test_a_bad_rule_is_history_rewrite() -> None:
    conn = _private()
    for field in ("viewer_rule", "body_rule"):

        def missing(result: dict[str, object], name: str = field) -> None:
            del result[name]

        _mutate(conn, missing)

        def empty(result: dict[str, object], name: str = field) -> None:
            result[name] = ""

        _mutate(conn, empty)

        def subclass(result: dict[str, object], name: str = field) -> None:
            result[name] = _Text("walk")

        _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_next_rule_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["next_rule"] = "walk"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["next_rule"] = _Text("drift")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["next_rule"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()
    for field in ("shared_gravity", "simulates", "grants_room"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, named)

        def counted(result: dict[str, object], name: str = field) -> None:
            result[name] = 0

        _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("neighbor-unstored")

    created = _with(conn, named)
    assert created["stored"] == "neighbor-unstored"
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
    assert _rows(conn) == [NEAR]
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
    assert _rows(conn) == [NEAR]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_line_open_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["line_open"] = True

    _mutate(conn, named)

    def closed(result: dict[str, object]) -> None:
        result["line_open"] = False

    _mutate(conn, closed)
    assert _tables(conn) == []


def test_a_null_line_open_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["line_open"] = None

    created = _with(conn, named)
    assert created["line_open"] is None
    assert _rows(conn) == [NEAR]
    assert "line_open" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_neighbor ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_next_rule_for_the_same_eleven_is_history_rewrite() -> None:
    conn = _private()
    planted = list(NEAR)
    planted[12] = "walk"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_shared_gravity_for_the_same_eleven_is_history_rewrite() -> None:
    conn = _private()
    planted = list(NEAR)
    planted[13] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_simulates_for_the_same_eleven_is_history_rewrite() -> None:
    conn = _private()
    planted = list(NEAR)
    planted[14] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_grants_room_for_the_same_eleven_is_history_rewrite() -> None:
    conn = _private()
    planted = list(NEAR)
    planted[15] = 1
    before = _plant(conn, planted)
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


def test_the_same_eleven_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["next_rule"] == "drift"
    assert again["shared_gravity"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_neighbor SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_neighbor")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
