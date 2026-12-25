"""A stream reader is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_reader as live  # noqa: E402
import sprawl_stream_reader as reader  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    node_id: str = "node-1",
    reader_id: str = "reader-1",
    stream_id: str = "stream-1",
    who: str = "agent",
    stood_room_id: str | None = "room-1",
    desk_room_id: str | None = "room-1",
    draws: int | None = None,
    wider: int = 1,
    acts: int = 0,
    pixels_on_node: int = 0,
) -> tuple[object, ...]:
    shown = 1 if who == "human" else 0
    if draws is not None:
        shown = draws
    return (
        "stream_reader",
        node_id,
        reader_id,
        stream_id,
        who,
        stood_room_id,
        desk_room_id,
        shown,
        wider,
        acts,
        pixels_on_node,
        1,
        1,
    )


AGENT = _row()
HUMAN = _row(who="human")
QUIET = _row(stood_room_id=None, desk_room_id=None)
OTHER_ROOM = _row(stood_room_id="room-2", desk_room_id="room-2")
OTHER_STREAM = _row(stream_id="stream-2")
OTHER_WHO = _row(reader_id="reader-2")
OTHER_NODE = _row(node_id="node-2")

_COLUMNS = """
    kind, node_id, reader_id, stream_id, reader,
    stood_room_id, desk_room_id, draws, wider, acts,
    pixels_on_node, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "reader_id": "reader-1",
        "stream_id": "stream-1",
        "reader": "agent",
        "stood_room_id": "room-1",
        "desk_room_id": "room-1",
        "reads_position": True,
        "reads_room": True,
        "reads_rule": True,
        "draws": False,
        "wider": True,
    }
    fields.update(overrides)
    if fields.get("reader") == "human" and "draws" not in overrides:
        fields["draws"] = True
    return live.store_stream_reader(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_reader'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_reader
            ORDER BY node_id, reader_id, stream_id, reader,
                stood_room_id, desk_room_id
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
    original = live.check_stream_reader

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_reader = wrapped
    try:
        with pytest.raises(reader.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_reader = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_reader

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_reader = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_reader = original


def test_an_agent_reads_the_stream_and_does_not_draw() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_reader"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["acts"] is False
    assert created["draws"] is False
    assert created["wider"] is True
    assert created["pixels_on_node"] is False
    assert created["reader"] == "agent"
    assert created["stood_room_id"] == "room-1"
    assert created["desk_room_id"] == "room-1"
    assert "reads_position" not in created
    assert "reads_room" not in created
    assert "reads_rule" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert again["draws"] is False
    assert _rows(conn) == [AGENT]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_reader)")
    ]
    assert names == [
        "kind",
        "node_id",
        "reader_id",
        "stream_id",
        "reader",
        "stood_room_id",
        "desk_room_id",
        "draws",
        "wider",
        "acts",
        "pixels_on_node",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names
    assert "reads_position" not in names
    assert "reads_room" not in names
    assert "reads_rule" not in names


def test_a_human_draws_and_is_another_row() -> None:
    conn = _private()
    agent = _save(conn)
    human = _save(conn, reader="human", draws=True)
    assert agent["draws"] is False
    assert human["reader"] == "human"
    assert human["draws"] is True
    assert human["acts"] is False
    assert human["wider"] is True
    assert human["stored"] is False
    again = _save(conn, reader="human", draws=True)
    assert again["stored"] is False
    assert _rows(conn) == [AGENT, HUMAN]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    stood = _save(conn)
    quiet = _save(conn, stood_room_id=None, desk_room_id=None)
    assert stood["stood_room_id"] == "room-1"
    assert quiet["stood_room_id"] is None
    assert quiet["desk_room_id"] is None
    assert quiet["draws"] is False
    assert quiet["stored"] is False
    assert _rows(conn) == [QUIET, AGENT]


def test_a_named_room_both_name_is_another_row() -> None:
    conn = _private()
    first = _save(conn)
    other = _save(conn, stood_room_id="room-2", desk_room_id="room-2")
    assert first["stood_room_id"] == "room-1"
    assert other["stood_room_id"] == "room-2"
    assert other["desk_room_id"] == "room-2"
    assert other["stored"] is False
    assert _rows(conn) == [AGENT, OTHER_ROOM]


def test_another_stream_reader_and_node_are_other_rows() -> None:
    conn = _private()
    first = _save(conn)
    stream = _save(conn, stream_id="stream-2")
    who = _save(conn, reader_id="reader-2")
    node = _save(conn, node_id="node-2")
    assert first["stream_id"] == "stream-1"
    assert stream["stream_id"] == "stream-2"
    assert who["reader_id"] == "reader-2"
    assert node["node_id"] == "node-2"
    assert node["stored"] is False
    assert _rows(conn) == [AGENT, OTHER_STREAM, OTHER_WHO, OTHER_NODE]


def test_the_desk_stays_on_the_stood_room() -> None:
    conn = _private()
    with pytest.raises(reader.ObservationError) as caught:
        _save(conn, desk_room_id="room-2")
    assert caught.value.code == "where_you_stand"
    created = _save(conn)
    assert created["desk_room_id"] == created["stood_room_id"]
    assert _rows(conn) == [AGENT]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"reader_id": ""}, "id_missing"),
        ({"reader_id": None}, "id_missing"),
        ({"reader_id": _Text("reader-1")}, "id_missing"),
        ({"stream_id": ""}, "id_missing"),
        ({"stream_id": None}, "id_missing"),
        ({"stream_id": _Text("stream-1")}, "id_missing"),
        ({"reader": ""}, "bad_reader"),
        ({"reader": None}, "bad_reader"),
        ({"reader": _Text("agent")}, "bad_reader"),
        ({"reader": "camera"}, "bad_reader"),
        ({"stood_room_id": ""}, "id_missing"),
        ({"stood_room_id": 1}, "id_missing"),
        ({"desk_room_id": ""}, "id_missing"),
        ({"desk_room_id": 1}, "id_missing"),
        ({"desk_room_id": "room-2"}, "where_you_stand"),
        ({"stood_room_id": None, "desk_room_id": "room-1"}, "where_you_stand"),
        ({"reads_position": False}, "facts_missing"),
        ({"reads_room": False}, "facts_missing"),
        ({"reads_rule": False}, "facts_missing"),
        ({"reads_position": None}, "facts_missing"),
        ({"reads_position": 1}, "facts_missing"),
        ({"draws": 1}, "bad_reader"),
        ({"draws": None}, "bad_reader"),
        ({"draws": True}, "not_a_view"),
        ({"reader": "human", "draws": False}, "view_draws"),
        ({"reader": "human", "draws": None}, "bad_reader"),
        ({"wider": False}, "wider_read"),
        ({"wider": None}, "wider_read"),
        ({"wider": 1}, "wider_read"),
        ({"joins": True}, "does_not_join"),
        ({"acts": True}, "does_not_act"),
        ({"pixels_on_node": True}, "not_on_the_node"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(reader.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(reader.ObservationError) as bad_store:
        live.store_stream_reader(
            None,
            node_id="node-1",
            reader_id="reader-secret",
            stream_id="stream-1",
            reader="camera",
            stood_room_id="room-1",
            desk_room_id="room-2",
            reads_position=False,
            reads_room=True,
            reads_rule=True,
            draws=True,
            wider=False,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [AGENT]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [AGENT]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [AGENT]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [AGENT]


def test_a_missing_draws_still_records_for_the_reader() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["draws"]

    agent = _with(conn, drop)
    assert "draws" not in agent
    human = _with(conn, drop, reader="human", draws=True)
    assert "draws" not in human
    assert _rows(conn) == [AGENT, HUMAN]


def test_a_missing_wider_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["wider"]

    created = _with(conn, drop)
    assert "wider" not in created
    assert _rows(conn) == [AGENT]


def test_a_missing_acts_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["acts"]

    created = _with(conn, drop)
    assert "acts" not in created
    assert _rows(conn) == [AGENT]


def test_a_missing_pixels_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["pixels_on_node"]

    created = _with(conn, drop)
    assert "pixels_on_node" not in created
    assert _rows(conn) == [AGENT]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_reach"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_reader")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "reader_id", "stream_id"):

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


def test_a_bad_reader_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["reader"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["reader"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["reader"] = _Text("agent")

    _mutate(conn, subclass)

    def outside(result: dict[str, object]) -> None:
        result["reader"] = "camera"

    _mutate(conn, outside)
    assert _tables(conn) == []


def test_a_bad_room_is_history_rewrite() -> None:
    conn = _private()
    for field in ("stood_room_id", "desk_room_id"):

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


def test_a_desk_that_differs_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["desk_room_id"] = "room-2"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_draws_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def counted(result: dict[str, object]) -> None:
        result["draws"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_draws_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["draws"] = True

    _mutate(conn, named)

    def quiet(result: dict[str, object]) -> None:
        result["draws"] = False

    _mutate(conn, quiet, reader="human", draws=True)
    assert _tables(conn) == []


def test_a_false_wider_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["wider"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["wider"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_acts_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["acts"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["acts"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_pixels_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["pixels_on_node"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["pixels_on_node"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_read_flag_is_history_rewrite() -> None:
    conn = _private()

    def position(result: dict[str, object]) -> None:
        result["reads_position"] = True

    _mutate(conn, position)

    def room(result: dict[str, object]) -> None:
        result["reads_room"] = False

    _mutate(conn, room)

    def rule(result: dict[str, object]) -> None:
        result["reads_rule"] = 1

    _mutate(conn, rule)
    assert _tables(conn) == []


def test_a_null_read_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["reads_position"] = None
        result["reads_room"] = None
        result["reads_rule"] = None

    created = _with(conn, named)
    assert created["reads_position"] is None
    assert created["reads_room"] is None
    assert created["reads_rule"] is None
    assert _rows(conn) == [AGENT]
    dumped = repr(_rows(conn))
    assert "reads_position" not in dumped
    assert "reads_room" not in dumped
    assert "reads_rule" not in dumped


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("reader-unstored")

    created = _with(conn, named)
    assert created["stored"] == "reader-unstored"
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
    assert _rows(conn) == [AGENT]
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
    assert _rows(conn) == [AGENT]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> None:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_reader ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )


def test_a_different_draws_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(AGENT)
    planted[7] = 1
    _plant(conn, planted)
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_wider_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(AGENT)
    planted[8] = 0
    _plant(conn, planted)
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_acts_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(AGENT)
    planted[9] = 1
    _plant(conn, planted)
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_pixels_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(AGENT)
    planted[10] = 1
    _plant(conn, planted)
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


def test_the_same_six_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["draws"] is False
    assert again["wider"] is True
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_reader SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_reader")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
