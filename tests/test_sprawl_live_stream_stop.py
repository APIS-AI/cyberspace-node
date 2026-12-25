"""A stream stop is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_stop as live  # noqa: E402
import sprawl_stream_stop as stop  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    node_id: str = "node-1",
    wall_id: str = "wall-1",
    owner_id: str = "owner-1",
    room_id: str | None = "room-1",
    blocking: int = 1,
    stops: int = 1,
    in_stream: int = 1,
    set_by: str = "owner",
    moves: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_stop",
        node_id,
        wall_id,
        owner_id,
        room_id,
        blocking,
        stops,
        in_stream,
        set_by,
        moves,
        1,
        1,
    )


STOP = _row()
OPEN = _row(blocking=0, stops=0)
QUIET = _row(room_id=None)
OTHER_WALL = _row(wall_id="wall-2")
OTHER_NODE = _row(node_id="node-2")
OTHER_OWNER = _row(owner_id="owner-2")

_COLUMNS = """
    kind, node_id, wall_id, owner_id, room_id, blocking,
    stops, in_stream, set_by, moves,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "wall_id": "wall-1",
        "owner_id": "owner-1",
        "room_id": "room-1",
        "blocking": True,
        "stops": True,
        "in_stream": True,
        "set_by": "owner",
        "moves": False,
    }
    fields.update(overrides)
    return live.store_stream_stop(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_stop'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_stop
            ORDER BY node_id, wall_id, owner_id, room_id, blocking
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
    original = live.check_stream_stop

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_stop = wrapped
    try:
        with pytest.raises(stop.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_stop = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_stop

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_stop = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_stop = original


def test_the_owner_rule_is_what_stops_the_step() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_stop"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["moves"] is False
    assert created["in_stream"] is True
    assert created["blocking"] is True
    assert created["stops"] is True
    assert created["set_by"] == "owner"
    assert type(created["set_by"]) is str
    assert created["wall_id"] == "wall-1"
    assert created["owner_id"] == "owner-1"
    assert created["room_id"] == "room-1"
    again = _save(conn)
    assert again["stored"] is False
    assert again["stops"] is True
    assert _rows(conn) == [STOP]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_stop)")
    ]
    assert names == [
        "kind",
        "node_id",
        "wall_id",
        "owner_id",
        "room_id",
        "blocking",
        "stops",
        "in_stream",
        "set_by",
        "moves",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names
    assert "joins" not in names


def test_a_mark_that_does_not_block_does_not_stop() -> None:
    conn = _private()
    closed = _save(conn)
    opened = _save(conn, blocking=False, stops=False)
    assert closed["blocking"] is True
    assert closed["stops"] is True
    assert opened["blocking"] is False
    assert opened["stops"] is False
    assert opened["in_stream"] is True
    assert opened["moves"] is False
    assert opened["stored"] is False
    again = _save(conn, blocking=False, stops=False)
    assert again["stored"] is False
    assert _rows(conn) == [OPEN, STOP]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    quiet = _save(conn, room_id=None)
    assert named["room_id"] == "room-1"
    assert quiet["room_id"] is None
    assert quiet["blocking"] is True
    assert quiet["stops"] is True
    assert quiet["stored"] is False
    again = _save(conn, room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [QUIET, STOP]


def test_another_wall_node_and_owner_are_other_rows() -> None:
    conn = _private()
    first = _save(conn)
    other = _save(conn, wall_id="wall-2")
    node = _save(conn, node_id="node-2")
    owner = _save(conn, owner_id="owner-2")
    assert first["wall_id"] == "wall-1"
    assert other["wall_id"] == "wall-2"
    assert node["node_id"] == "node-2"
    assert owner["owner_id"] == "owner-2"
    assert owner["stops"] is True
    assert owner["stored"] is False
    assert _rows(conn) == [STOP, OTHER_OWNER, OTHER_WALL, OTHER_NODE]


def test_a_string_subclass_set_by_still_records_as_owner() -> None:
    conn = _private()
    created = _save(conn, set_by=_Text("owner"))
    assert created["set_by"] == "owner"
    assert type(created["set_by"]) is str
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [STOP]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert created["moves"] is False
    assert _rows(conn) == [STOP]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"wall_id": ""}, "id_missing"),
        ({"wall_id": None}, "id_missing"),
        ({"wall_id": _Text("wall-1")}, "id_missing"),
        ({"owner_id": ""}, "id_missing"),
        ({"owner_id": None}, "id_missing"),
        ({"owner_id": _Text("owner-1")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
        ({"in_stream": False}, "not_in_stream"),
        ({"in_stream": None}, "not_in_stream"),
        ({"in_stream": 1}, "not_in_stream"),
        ({"set_by": "plugin"}, "not_owner"),
        ({"set_by": ""}, "not_owner"),
        ({"set_by": None}, "not_owner"),
        ({"set_by": _Text("plugin")}, "not_owner"),
        ({"set_by": 1}, "not_owner"),
        ({"blocking": 1}, "bad_blocking"),
        ({"blocking": 0}, "bad_blocking"),
        ({"blocking": None}, "bad_blocking"),
        ({"blocking": "yes"}, "bad_blocking"),
        ({"stops": False}, "not_the_mark"),
        ({"stops": 1}, "bad_blocking"),
        ({"stops": None}, "bad_blocking"),
        ({"blocking": False, "stops": True}, "not_the_mark"),
        ({"moves": True}, "does_not_move"),
        ({"moves": 1}, "does_not_move"),
        ({"moves": None}, "does_not_move"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(stop.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(stop.ObservationError) as bad_store:
        live.store_stream_stop(
            None,
            node_id="node-1",
            wall_id="stop-secret",
            owner_id="owner-1",
            room_id="room-1",
            blocking=True,
            stops=True,
            in_stream=False,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [STOP]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [STOP]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [STOP]


def test_a_missing_stops_records_the_blocking_value() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["stops"]

    created = _with(conn, drop)
    assert "stops" not in created
    assert _rows(conn) == [STOP]
    opened = _with(conn, drop, blocking=False, stops=False)
    assert "stops" not in opened
    assert _rows(conn) == [OPEN, STOP]


def test_a_missing_in_stream_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["in_stream"]

    created = _with(conn, drop)
    assert "in_stream" not in created
    assert _rows(conn) == [STOP]


def test_a_missing_set_by_still_records_as_owner() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["set_by"]

    created = _with(conn, drop)
    assert "set_by" not in created
    assert _rows(conn) == [STOP]


def test_a_missing_moves_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["moves"]

    created = _with(conn, drop)
    assert "moves" not in created
    assert _rows(conn) == [STOP]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [STOP]
    assert "joins" not in repr(_rows(conn))


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_paint"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_stop")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "wall_id", "owner_id"):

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


def test_a_blocking_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["blocking"]

    _mutate(conn, missing)

    def counted(result: dict[str, object]) -> None:
        result["blocking"] = 1

    _mutate(conn, counted)

    def zero(result: dict[str, object]) -> None:
        result["blocking"] = 0

    _mutate(conn, zero)
    assert _tables(conn) == []


def test_a_stops_that_is_not_the_mark_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stops"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["stops"] = 1

    _mutate(conn, counted)

    def opened(result: dict[str, object]) -> None:
        result["stops"] = True

    _mutate(conn, opened, blocking=False, stops=False)
    assert _tables(conn) == []


def test_a_false_in_stream_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["in_stream"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["in_stream"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_bad_set_by_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["set_by"] = "plugin"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["set_by"] = _Text("owner")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["set_by"] = 1

    _mutate(conn, counted)

    def empty(result: dict[str, object]) -> None:
        result["set_by"] = ""

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_a_true_moves_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["moves"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["moves"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["joins"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("stop-unstored")

    created = _with(conn, named)
    assert created["stored"] == "stop-unstored"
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
    assert _rows(conn) == [STOP]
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
    assert _rows(conn) == [STOP]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_stop ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_stops_for_the_same_five_is_history_rewrite() -> None:
    conn = _private()
    planted = list(STOP)
    planted[6] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_in_stream_for_the_same_five_is_history_rewrite() -> None:
    conn = _private()
    planted = list(STOP)
    planted[7] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_set_by_for_the_same_five_is_history_rewrite() -> None:
    conn = _private()
    planted = list(STOP)
    planted[8] = "plugin"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_moves_for_the_same_five_is_history_rewrite() -> None:
    conn = _private()
    planted = list(STOP)
    planted[9] = 1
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


def test_the_same_five_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["stops"] is True
    assert again["moves"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_stop SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_stop")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
