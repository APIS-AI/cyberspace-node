"""A scaffold agent is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_agent as live  # noqa: E402
import sprawl_scaffold_agent as agent  # noqa: E402


class _Text(str):
    pass


def _row(reader_id: str = "agent-1", room_id: str = "room-1") -> tuple[object, ...]:
    return (
        "scaffold_agent",
        "node-1",
        reader_id,
        room_id,
        1,
        1,
        1,
        0,
        0,
        0,
        1,
        1,
    )


AGENT = _row()
ROOM = _row(room_id="room-2")
READER = _row(reader_id="agent-2")

_COLUMNS = """
    kind, node_id, reader_id, room_id, reads_scene, reads_messages,
    reads_positions, runs_scaffold, runs_neural, draws, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "reader_id": "agent-1",
        "room_id": "room-1",
        "reads_scene": True,
        "reads_messages": True,
        "reads_positions": True,
    }
    fields.update(overrides)
    return live.store_scaffold_agent(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_agent'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_agent
            ORDER BY node_id, reader_id, room_id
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
    original = live.check_scaffold_agent

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_agent = wrapped
    try:
        with pytest.raises(agent.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_agent = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_agent

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_agent = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_agent = original


def test_an_agent_reads_the_same_room_from_json() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_agent"
    assert created["stored"] is False
    assert created["reads_scene"] is True
    assert created["reads_messages"] is True
    assert created["reads_positions"] is True
    assert created["runs_scaffold"] is False
    assert created["runs_neural"] is False
    assert created["draws"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [AGENT]


def test_each_reader_and_room_is_its_own_row() -> None:
    conn = _private()
    first = _save(conn)
    room = _save(conn, room_id="room-2")
    reader = _save(conn, reader_id="agent-2")
    assert first["room_id"] == "room-1"
    assert room["room_id"] == "room-2"
    assert reader["reader_id"] == "agent-2"
    assert reader["reads_positions"] is True
    assert _rows(conn) == [AGENT, ROOM, READER]


def test_a_false_visual_flag_stays_off_as_false() -> None:
    conn = _private()
    created = _save(conn, runs_scaffold=False, runs_neural=False, draws=False)
    assert created["runs_scaffold"] is False
    assert created["draws"] is False
    assert _rows(conn) == [AGENT]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"reads_scene": False}, "json_missing"),
        ({"reads_messages": False}, "json_missing"),
        ({"reads_positions": False}, "json_missing"),
        ({"reads_scene": 1}, "json_missing"),
        ({"reads_messages": 1}, "json_missing"),
        ({"reads_positions": None}, "json_missing"),
        ({"runs_scaffold": True}, "no_visual_layer"),
        ({"runs_scaffold": 1}, "no_visual_layer"),
        ({"runs_neural": True}, "no_visual_layer"),
        ({"runs_neural": 1}, "no_visual_layer"),
        ({"draws": True}, "does_not_draw"),
        ({"draws": 1}, "does_not_draw"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"reader_id": ""}, "id_missing"),
        ({"reader_id": _Text("agent-1")}, "id_missing"),
        ({"reader_id": None}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(agent.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(agent.ObservationError) as bad_store:
        live.store_scaffold_agent(
            None,
            node_id="node-1",
            reader_id="agent-1",
            room_id="room-1",
            reads_scene=False,
            reads_messages=True,
            reads_positions=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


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


def test_a_missing_read_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for name in (
            "reads_scene",
            "reads_messages",
            "reads_positions",
            "runs_scaffold",
            "runs_neural",
            "draws",
        ):
            del result[name]

    created = _with(conn, drop)
    assert "reads_scene" not in created
    assert "draws" not in created
    assert _rows(conn) == [AGENT]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_swap"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_agent")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_missing_json_surface_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["reads_scene"] = False

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_scaffold_view_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["runs_scaffold"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_neural_view_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["runs_neural"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_draw_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["draws"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("agent-unstored")

    created = _with(conn, named)
    assert created["stored"] == "agent-unstored"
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


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_true_runs_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["runs"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_runs_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["runs"] = False

    created = _with(conn, named)
    assert created["runs"] is False
    assert _rows(conn) == [AGENT]
    assert "runs" not in repr(_rows(conn))


def test_a_planted_draw_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(AGENT)
    planted[9] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_agent ({_COLUMNS})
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


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn, room_id="room-2")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, room_id="room-2")
    assert again["stored"] is False
    assert again["room_id"] == "room-2"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_agent SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_agent")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
