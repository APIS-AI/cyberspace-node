"""A stream wall is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_wall as live  # noqa: E402
import sprawl_stream_wall as wall  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    node_id: str = "node-1",
    wall_id: str = "wall-1",
    room_id: str | None = "room-1",
    blocking: int = 1,
    cuts_view: int = 1,
    in_stream: int = 1,
    marked_by: str = "node",
    hides: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_wall",
        node_id,
        wall_id,
        room_id,
        blocking,
        cuts_view,
        in_stream,
        marked_by,
        hides,
        1,
        1,
    )


WALL = _row()
OPEN = _row(blocking=0, cuts_view=0)
QUIET = _row(room_id=None)
OTHER_WALL = _row(wall_id="wall-2")
OTHER_NODE = _row(node_id="node-2")

_COLUMNS = """
    kind, node_id, wall_id, room_id, blocking,
    cuts_view, in_stream, marked_by, hides,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "wall_id": "wall-1",
        "room_id": "room-1",
        "in_stream": True,
        "blocking": True,
        "cuts_view": True,
        "marked_by": "node",
        "hides": False,
    }
    fields.update(overrides)
    return live.store_stream_wall(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_wall'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_wall
            ORDER BY node_id, wall_id, room_id, blocking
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
    original = live.check_stream_wall

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_wall = wrapped
    try:
        with pytest.raises(wall.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_wall = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_wall

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_wall = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_wall = original


def test_the_mark_is_what_cuts_the_view() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_wall"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["hides"] is False
    assert created["in_stream"] is True
    assert created["blocking"] is True
    assert created["cuts_view"] is True
    assert created["marked_by"] == "node"
    assert type(created["marked_by"]) is str
    assert created["wall_id"] == "wall-1"
    assert created["room_id"] == "room-1"
    again = _save(conn)
    assert again["stored"] is False
    assert again["cuts_view"] is True
    assert _rows(conn) == [WALL]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_wall)")
    ]
    assert names == [
        "kind",
        "node_id",
        "wall_id",
        "room_id",
        "blocking",
        "cuts_view",
        "in_stream",
        "marked_by",
        "hides",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names


def test_a_mark_that_does_not_block_does_not_cut() -> None:
    conn = _private()
    closed = _save(conn)
    opened = _save(conn, blocking=False, cuts_view=False)
    assert closed["blocking"] is True
    assert closed["cuts_view"] is True
    assert opened["blocking"] is False
    assert opened["cuts_view"] is False
    assert opened["in_stream"] is True
    assert opened["hides"] is False
    assert opened["stored"] is False
    again = _save(conn, blocking=False, cuts_view=False)
    assert again["stored"] is False
    assert _rows(conn) == [OPEN, WALL]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    quiet = _save(conn, room_id=None)
    assert named["room_id"] == "room-1"
    assert quiet["room_id"] is None
    assert quiet["blocking"] is True
    assert quiet["cuts_view"] is True
    assert quiet["stored"] is False
    again = _save(conn, room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [QUIET, WALL]


def test_another_wall_and_node_are_other_rows() -> None:
    conn = _private()
    first = _save(conn)
    other = _save(conn, wall_id="wall-2")
    node = _save(conn, node_id="node-2")
    assert first["wall_id"] == "wall-1"
    assert other["wall_id"] == "wall-2"
    assert node["node_id"] == "node-2"
    assert node["cuts_view"] is True
    assert node["stored"] is False
    assert _rows(conn) == [WALL, OTHER_WALL, OTHER_NODE]


def test_a_string_subclass_marked_by_still_records_as_node() -> None:
    conn = _private()
    created = _save(conn, marked_by=_Text("node"))
    assert created["marked_by"] == "node"
    assert type(created["marked_by"]) is str
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [WALL]


def test_a_non_bool_hide_that_the_check_accepts_still_records() -> None:
    conn = _private()
    created = _save(conn, hides=1)
    assert created["hides"] is False
    assert created["cuts_view"] is True
    assert _rows(conn) == [WALL]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [WALL]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"wall_id": ""}, "id_missing"),
        ({"wall_id": None}, "id_missing"),
        ({"wall_id": _Text("wall-1")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
        ({"in_stream": False}, "not_in_stream"),
        ({"in_stream": None}, "not_in_stream"),
        ({"in_stream": 1}, "not_in_stream"),
        ({"marked_by": "plugin"}, "not_node"),
        ({"marked_by": ""}, "not_node"),
        ({"marked_by": None}, "not_node"),
        ({"marked_by": _Text("plugin")}, "not_node"),
        ({"marked_by": 1}, "not_node"),
        ({"blocking": 1}, "bad_blocking"),
        ({"blocking": 0}, "bad_blocking"),
        ({"blocking": None}, "bad_blocking"),
        ({"blocking": "yes"}, "bad_blocking"),
        ({"cuts_view": False}, "not_the_mark"),
        ({"cuts_view": 1}, "bad_blocking"),
        ({"cuts_view": None}, "bad_blocking"),
        ({"blocking": False, "cuts_view": True}, "not_the_mark"),
        ({"joins": True}, "does_not_join"),
        ({"hides": True}, "does_not_hide"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(wall.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(wall.ObservationError) as bad_store:
        live.store_stream_wall(
            None,
            node_id="node-1",
            wall_id="wall-secret",
            room_id="room-1",
            in_stream=False,
            blocking=True,
            cuts_view=False,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [WALL]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [WALL]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [WALL]


def test_a_missing_cuts_view_records_the_blocking_value() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["cuts_view"]

    created = _with(conn, drop)
    assert "cuts_view" not in created
    assert _rows(conn) == [WALL]
    quiet = _private()
    opened = _with(quiet, drop, blocking=False, cuts_view=False)
    assert "cuts_view" not in opened
    assert opened["blocking"] is False
    assert _rows(quiet) == [OPEN]


def test_a_missing_in_stream_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["in_stream"]

    created = _with(conn, drop)
    assert "in_stream" not in created
    assert _rows(conn) == [WALL]


def test_a_missing_marked_by_still_records_as_node() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["marked_by"]

    created = _with(conn, drop)
    assert "marked_by" not in created
    assert _rows(conn) == [WALL]


def test_a_missing_hides_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["hides"]

    created = _with(conn, drop)
    assert "hides" not in created
    assert _rows(conn) == [WALL]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_reader"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_wall")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "wall_id"):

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


def test_a_cuts_view_that_is_not_the_mark_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["cuts_view"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["cuts_view"] = 1

    _mutate(conn, counted)

    def opened(result: dict[str, object]) -> None:
        result["cuts_view"] = True

    _mutate(conn, opened, blocking=False, cuts_view=False)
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


def test_a_bad_marked_by_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["marked_by"] = "plugin"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["marked_by"] = _Text("node")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["marked_by"] = 1

    _mutate(conn, counted)

    def empty(result: dict[str, object]) -> None:
        result["marked_by"] = ""

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_a_true_hides_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["hides"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["hides"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("wall-unstored")

    created = _with(conn, named)
    assert created["stored"] == "wall-unstored"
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
    assert _rows(conn) == [WALL]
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
    assert _rows(conn) == [WALL]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_wall ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_cuts_view_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WALL)
    planted[5] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_in_stream_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WALL)
    planted[6] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_marked_by_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WALL)
    planted[7] = "plugin"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_hides_for_the_same_four_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WALL)
    planted[8] = 1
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


def test_the_same_four_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["cuts_view"] is True
    assert again["blocking"] is True
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_wall SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_wall")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
