"""A stream rule is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_rule as live  # noqa: E402
import sprawl_stream_rule as rule  # noqa: E402


class _Text(str):
    pass


class _Whole(int):
    pass


class _Walls(tuple):
    pass


def _i(value: int) -> bytes:
    return b"i" + str(value).encode("ascii")


def _f(value: float) -> bytes:
    return b"f" + struct.pack(">d", value)


def _row(
    *,
    room_id: str | None = "room-1",
    sight: bytes | None = None,
    hearing: bytes | None = None,
    gravity: bytes | None = None,
    speed: bytes | None = None,
    blocking: str = "door\nlamp",
) -> tuple[object, ...]:
    return (
        "stream_rule",
        "node-1",
        room_id,
        _i(40) if sight is None else sight,
        _i(20) if hearing is None else hearing,
        _i(-10) if gravity is None else gravity,
        _i(4) if speed is None else speed,
        blocking,
        1,
        0,
        1,
        1,
    )


RULE = _row()
FLOAT_RULE = _row(
    sight=_f(40.0),
    hearing=_f(20.0),
    gravity=_f(-10.0),
    speed=_f(4.0),
)
PARTIAL = _row(sight=_f(40.0))
QUIET = _row(room_id=None)
OPEN = _row(blocking="")
SINGLE = _row(blocking="door")
FLIP = _row(blocking="lamp\ndoor")
OTHER = _row(room_id="room-2")

_COLUMNS = """
    kind, node_id, room_id,
    sight_meters, hearing_meters, gravity, speed_meters,
    blocking, shared, writes_position, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "room_id": "room-1",
        "sight_meters": 40,
        "hearing_meters": 20,
        "gravity": -10,
        "speed_meters": 4,
        "granted": True,
        "before_tick": True,
        "blocking": ("door", "lamp"),
    }
    fields.update(overrides)
    return live.store_stream_rule(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_rule'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_rule
            ORDER BY node_id, room_id,
                sight_meters, hearing_meters, gravity, speed_meters,
                blocking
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
    original = live.check_stream_rule

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_rule = wrapped
    try:
        with pytest.raises(rule.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_rule = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_stream_rule

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_rule = wrapped
    try:
        return _save(conn)
    finally:
        live.check_stream_rule = original


def test_physics_is_once_per_room() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_rule"
    assert created["stored"] is False
    assert created["shared"] is True
    assert created["writes_position"] is False
    assert created["joins"] is False
    assert created["blocking"] == ("door", "lamp")
    assert created["sight_meters"] == 40
    assert created["gravity"] == -10
    assert "granted" not in created
    assert "before_tick" not in created
    assert "per_connection" not in created
    assert "pixels" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [RULE]
    assert _rows(conn)[0][7] == "door\nlamp"
    assert not str(_rows(conn)[0][7]).endswith("\n")


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(
        conn,
        sight_meters=40.0,
        hearing_meters=20.0,
        gravity=-10.0,
        speed_meters=4.0,
    )
    partial = _save(conn, sight_meters=40.0)
    other = _save(conn, room_id="room-2")
    assert whole["sight_meters"] == 40
    assert floated["sight_meters"] == 40.0
    assert floated["gravity"] == -10.0
    assert floated["shared"] is True
    assert partial["sight_meters"] == 40.0
    assert partial["hearing_meters"] == 20
    assert other["room_id"] == "room-2"
    assert other["writes_position"] is False
    assert _rows(conn) == [FLOAT_RULE, PARTIAL, RULE, OTHER]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    quiet = _save(conn, room_id=None)
    assert named["room_id"] == "room-1"
    assert quiet["room_id"] is None
    assert quiet["shared"] is True
    assert quiet["stored"] is False
    again = _save(conn, room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [QUIET, RULE]


def test_blocking_order_is_another_row() -> None:
    conn = _private()
    walls = _save(conn)
    flipped = _save(conn, blocking=("lamp", "door"))
    opened = _save(conn, blocking=())
    single = _save(conn, blocking=("door",))
    listed = _save(conn, blocking=["door", "lamp"])
    assert walls["blocking"] == ("door", "lamp")
    assert flipped["blocking"] == ("lamp", "door")
    assert opened["blocking"] == ()
    assert single["blocking"] == ("door",)
    assert listed["blocking"] == ("door", "lamp")
    assert listed["stored"] is False
    assert _rows(conn) == [OPEN, SINGLE, RULE, FLIP]
    assert _rows(conn)[1][7] == "door"
    assert "\n" not in str(_rows(conn)[1][7])
    assert not str(_rows(conn)[3][7]).endswith("\n")


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"sight_meters": -1}, "id_missing"),
        ({"hearing_meters": -0.1}, "id_missing"),
        ({"gravity": float("nan")}, "id_missing"),
        ({"speed_meters": float("inf")}, "id_missing"),
        ({"speed_meters": True}, "id_missing"),
        ({"sight_meters": "40"}, "id_missing"),
        ({"sight_meters": _Whole(40)}, "id_missing"),
        ({"sight_meters": None}, "id_missing"),
        ({"granted": False}, "grant_required"),
        ({"granted": None}, "grant_required"),
        ({"granted": 1}, "grant_required"),
        ({"before_tick": False}, "before_the_tick"),
        ({"before_tick": None}, "before_the_tick"),
        ({"shared": False}, "once_per_room"),
        ({"shared": 1}, "once_per_room"),
        ({"per_connection": True}, "once_per_room"),
        ({"per_connection": "no"}, "once_per_room"),
        ({"blocking": "wall"}, "bad_blocking"),
        ({"blocking": None}, "bad_blocking"),
        ({"blocking": ("door", "door")}, "duplicate_blocker"),
        ({"blocking": ("",)}, "id_missing"),
        ({"blocking": (_Text("door"),)}, "id_missing"),
        ({"joins": True}, "does_not_join"),
        ({"writes_position": True}, "does_not_write"),
        ({"pixels": True}, "not_on_the_node"),
        ({"skeleton": True}, "not_on_the_node"),
        ({"camera": True}, "not_on_the_node"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(rule.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(rule.ObservationError) as bad_store:
        live.store_stream_rule(
            None,
            node_id="node-1",
            room_id="room-1",
            sight_meters=40,
            hearing_meters=20,
            gravity=-10,
            speed_meters=4,
            granted=True,
            before_tick=True,
            blocking=("rule-secret",),
            writes_position=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [RULE]


def test_a_non_bool_writes_position_still_records_as_false() -> None:
    conn = _private()
    created = _save(conn, writes_position=1)
    assert created["writes_position"] is False
    assert _rows(conn) == [RULE]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [RULE]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [RULE]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [RULE]


def test_a_missing_shared_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["shared"]

    created = _with(conn, drop)
    assert "shared" not in created
    assert _rows(conn) == [RULE]


def test_a_missing_writes_position_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["writes_position"]

    created = _with(conn, drop)
    assert "writes_position" not in created
    assert _rows(conn) == [RULE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "object_stream_body"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_rule")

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
        result["sight_meters"] = "40"

    _mutate(conn, named)

    def flagged(result: dict[str, object]) -> None:
        result["hearing_meters"] = True

    _mutate(conn, flagged)

    def infinite(result: dict[str, object]) -> None:
        result["gravity"] = float("nan")

    _mutate(conn, infinite)

    def missing(result: dict[str, object]) -> None:
        del result["speed_meters"]

    _mutate(conn, missing)
    assert _tables(conn) == []


def test_a_bad_blocking_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["blocking"]

    _mutate(conn, missing)

    def listed(result: dict[str, object]) -> None:
        result["blocking"] = ["door", "lamp"]

    _mutate(conn, listed)

    def subclass(result: dict[str, object]) -> None:
        result["blocking"] = _Walls(("door", "lamp"))

    _mutate(conn, subclass)

    def empty(result: dict[str, object]) -> None:
        result["blocking"] = ("door", "")

    _mutate(conn, empty)

    def text(result: dict[str, object]) -> None:
        result["blocking"] = (_Text("door"),)

    _mutate(conn, text)

    def repeated(result: dict[str, object]) -> None:
        result["blocking"] = ("door", "lamp", "door")

    _mutate(conn, repeated)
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


def test_a_true_writes_position_is_history_rewrite() -> None:
    conn = _private()

    def flagged(result: dict[str, object]) -> None:
        result["writes_position"] = True

    _mutate(conn, flagged)

    def counted(result: dict[str, object]) -> None:
        result["writes_position"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_grant_is_history_rewrite() -> None:
    conn = _private()
    for field in ("granted", "before_tick", "per_connection"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = "plugin"

        _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_grant_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["granted"] = None
        result["before_tick"] = None
        result["per_connection"] = None

    created = _with(conn, named)
    assert created["granted"] is None
    assert created["before_tick"] is None
    assert created["per_connection"] is None
    assert _rows(conn) == [RULE]
    assert "granted" not in repr(_rows(conn))
    assert "before_tick" not in repr(_rows(conn))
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
    assert _rows(conn) == [RULE]
    assert "pixels" not in repr(_rows(conn))
    assert "skeleton" not in repr(_rows(conn))
    assert "camera" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("rule-unstored")

    created = _with(conn, named)
    assert created["stored"] == "rule-unstored"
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
    assert _rows(conn) == [RULE]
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
    assert _rows(conn) == [RULE]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_shared_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(RULE)
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_rule ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_writes_position_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(RULE)
    planted[9] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_rule ({_COLUMNS})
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
    assert again["writes_position"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_rule SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_rule")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
