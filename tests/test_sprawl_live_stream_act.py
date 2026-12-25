"""A stream act is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_act as live  # noqa: E402
import sprawl_stream_act as act  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    node_id: str = "node-1",
    reader_id: str = "reader-1",
    body_id: str = "body-1",
    room_id: str | None = "room-1",
    stood_room_id: str | None = "stood-1",
    movement_rule: str = "walk",
    action_room_id: str | None = "room-1",
    acts: int = 1,
    performs: int = 0,
    draws: int = 0,
    moves_stand: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_act",
        node_id,
        reader_id,
        body_id,
        room_id,
        stood_room_id,
        movement_rule,
        action_room_id,
        acts,
        performs,
        draws,
        moves_stand,
        1,
        1,
    )


ACT = _row()
QUIET = _row(room_id=None, action_room_id=None)
HOME = _row(stood_room_id=None)
OTHER_STOOD = _row(stood_room_id="stood-2")
OTHER_READER = _row(reader_id="reader-2")
OTHER_BODY = _row(body_id="body-2")
OTHER_RULE = _row(movement_rule="step")

_COLUMNS = """
    kind, node_id, reader_id, body_id, room_id, stood_room_id,
    movement_rule, action_room_id, acts, performs, draws, moves_stand,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "reader_id": "reader-1",
        "body_id": "body-1",
        "room_id": "room-1",
        "action_room_id": "room-1",
        "stood_room_id": "stood-1",
        "movement_rule": "walk",
        "reads_position": True,
        "reads_room": True,
        "reads_rule": True,
        "acts": True,
        "performs": False,
        "moves_stand": False,
        "draws": False,
    }
    fields.update(overrides)
    return live.store_stream_act(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_act'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_act
            ORDER BY node_id, reader_id, body_id, room_id,
                stood_room_id, movement_rule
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
    original = live.check_stream_act

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_act = wrapped
    try:
        with pytest.raises(act.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_act = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_stream_act

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_act = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_stream_act = original


def test_the_action_names_the_room_on_the_record() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_act"
    assert created["stored"] is False
    assert created["joins"] is False
    assert created["acts"] is True
    assert created["performs"] is False
    assert created["draws"] is False
    assert created["moves_stand"] is False
    assert created["room_id"] == "room-1"
    assert created["action_room_id"] == "room-1"
    assert created["stood_room_id"] == "stood-1"
    assert created["movement_rule"] == "walk"
    assert created["reader_id"] == "reader-1"
    assert created["body_id"] == "body-1"
    assert "reads_position" not in created
    assert "reads_room" not in created
    assert "reads_rule" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert again["action_room_id"] == "room-1"
    assert _rows(conn) == [ACT]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_stream_act)")
    ]
    assert names == [
        "kind",
        "node_id",
        "reader_id",
        "body_id",
        "room_id",
        "stood_room_id",
        "movement_rule",
        "action_room_id",
        "acts",
        "performs",
        "draws",
        "moves_stand",
        "accepted",
        "readable",
    ]
    assert "balance" not in names
    assert "fee" not in names
    assert "joins" not in names
    assert "reads_position" not in names
    assert "reads_room" not in names
    assert "reads_rule" not in names


def test_a_different_stood_room_is_another_row() -> None:
    conn = _private()
    first = _save(conn)
    other = _save(conn, stood_room_id="stood-2")
    assert first["stood_room_id"] == "stood-1"
    assert other["stood_room_id"] == "stood-2"
    assert other["room_id"] == "room-1"
    assert other["action_room_id"] == "room-1"
    assert other["moves_stand"] is False
    assert other["stored"] is False
    again = _save(conn, stood_room_id="stood-2")
    assert again["stored"] is False
    assert _rows(conn) == [ACT, OTHER_STOOD]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    quiet = _save(conn, room_id=None, action_room_id=None)
    assert named["room_id"] == "room-1"
    assert named["action_room_id"] == "room-1"
    assert quiet["room_id"] is None
    assert quiet["action_room_id"] is None
    assert quiet["stood_room_id"] == "stood-1"
    assert quiet["stored"] is False
    again = _save(conn, room_id=None, action_room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [QUIET, ACT]


def test_a_null_stood_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    home = _save(conn, stood_room_id=None)
    assert named["stood_room_id"] == "stood-1"
    assert home["stood_room_id"] is None
    assert home["room_id"] == "room-1"
    assert home["action_room_id"] == "room-1"
    assert home["moves_stand"] is False
    assert home["stored"] is False
    again = _save(conn, stood_room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [HOME, ACT]


def test_another_reader_body_and_rule_are_other_rows() -> None:
    conn = _private()
    first = _save(conn)
    reader = _save(conn, reader_id="reader-2")
    body = _save(conn, body_id="body-2")
    rule = _save(conn, movement_rule="step")
    assert first["reader_id"] == "reader-1"
    assert reader["reader_id"] == "reader-2"
    assert body["body_id"] == "body-2"
    assert rule["movement_rule"] == "step"
    assert rule["performs"] is False
    assert rule["stored"] is False
    assert _rows(conn) == [OTHER_RULE, ACT, OTHER_BODY, OTHER_READER]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert created["moves_stand"] is False
    assert _rows(conn) == [ACT]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"reader_id": ""}, "id_missing"),
        ({"reader_id": None}, "id_missing"),
        ({"reader_id": _Text("reader-1")}, "id_missing"),
        ({"body_id": ""}, "id_missing"),
        ({"body_id": None}, "id_missing"),
        ({"body_id": _Text("body-1")}, "id_missing"),
        ({"movement_rule": ""}, "id_missing"),
        ({"movement_rule": None}, "id_missing"),
        ({"movement_rule": _Text("walk")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
        ({"stood_room_id": ""}, "id_missing"),
        ({"stood_room_id": _Text("stood-1")}, "id_missing"),
        ({"stood_room_id": 1}, "id_missing"),
        ({"action_room_id": ""}, "id_missing"),
        ({"action_room_id": _Text("room-1")}, "id_missing"),
        ({"action_room_id": 1}, "id_missing"),
        ({"action_room_id": "other"}, "fact_mismatch"),
        ({"action_room_id": None}, "fact_mismatch"),
        ({"room_id": None, "action_room_id": "room-1"}, "fact_mismatch"),
        ({"acts": False}, "not_an_act"),
        ({"acts": None}, "not_an_act"),
        ({"acts": 1}, "not_an_act"),
        ({"reads_position": False}, "facts_missing"),
        ({"reads_position": None}, "facts_missing"),
        ({"reads_position": 1}, "facts_missing"),
        ({"reads_room": False}, "facts_missing"),
        ({"reads_rule": False}, "facts_missing"),
        ({"performs": True}, "does_not_perform"),
        ({"performs": 1}, "does_not_perform"),
        ({"performs": None}, "does_not_perform"),
        ({"moves_stand": True}, "does_not_join"),
        ({"moves_stand": 1}, "does_not_join"),
        ({"moves_stand": None}, "does_not_join"),
        ({"draws": True}, "not_a_view"),
        ({"draws": 1}, "not_a_view"),
        ({"draws": None}, "not_a_view"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(act.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(act.ObservationError) as bad_store:
        live.store_stream_act(
            None,
            node_id="node-1",
            reader_id="reader-1",
            body_id="act-secret",
            room_id="room-1",
            action_room_id="room-1",
            stood_room_id="stood-1",
            movement_rule="walk",
            reads_position=False,
            reads_room=True,
            reads_rule=True,
            acts=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [ACT]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [ACT]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [ACT]


def test_a_missing_action_room_records_the_room() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["action_room_id"]

    created = _with(conn, drop)
    assert "action_room_id" not in created
    assert _rows(conn) == [ACT]
    quiet = _with(conn, drop, room_id=None, action_room_id=None)
    assert "action_room_id" not in quiet
    assert _rows(conn) == [QUIET, ACT]


def test_a_missing_acts_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["acts"]

    created = _with(conn, drop)
    assert "acts" not in created
    assert _rows(conn) == [ACT]


def test_a_missing_false_bit_records_as_false() -> None:
    conn = _private()
    for field in ("performs", "draws", "moves_stand"):

        def drop(result: dict[str, object], name: str = field) -> None:
            del result[name]

        created = _with(conn, drop)
        assert field not in created
    assert _rows(conn) == [ACT]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [ACT]
    assert "joins" not in repr(_rows(conn))


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_stop"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_act")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "reader_id", "body_id", "movement_rule"):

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


def test_a_bad_stood_room_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["stood_room_id"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["stood_room_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["stood_room_id"] = _Text("stood-1")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["stood_room_id"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_bad_action_room_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["action_room_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["action_room_id"] = _Text("room-1")

    _mutate(conn, subclass)

    def counted(result: dict[str, object]) -> None:
        result["action_room_id"] = 1

    _mutate(conn, counted)

    def other(result: dict[str, object]) -> None:
        result["action_room_id"] = "other"

    _mutate(conn, other)

    def cleared(result: dict[str, object]) -> None:
        result["action_room_id"] = None

    _mutate(conn, cleared)

    def named(result: dict[str, object]) -> None:
        result["action_room_id"] = "room-1"

    _mutate(conn, named, room_id=None, action_room_id=None)
    assert _tables(conn) == []


def test_a_false_acts_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["acts"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["acts"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_true_fixed_bit_is_history_rewrite() -> None:
    conn = _private()
    for field in ("performs", "draws", "moves_stand"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, named)

        def counted(result: dict[str, object], name: str = field) -> None:
            result[name] = 0

        _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["joins"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_fact_is_history_rewrite() -> None:
    conn = _private()
    for field in ("reads_position", "reads_room", "reads_rule"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, named)

        def closed(result: dict[str, object], name: str = field) -> None:
            result[name] = False

        _mutate(conn, closed)
    assert _tables(conn) == []


def test_a_null_fact_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["reads_position"] = None
        result["reads_room"] = None
        result["reads_rule"] = None

    created = _with(conn, named)
    assert created["reads_position"] is None
    assert created["reads_room"] is None
    assert created["reads_rule"] is None
    assert _rows(conn) == [ACT]
    assert "reads_position" not in repr(_rows(conn))
    assert "reads_room" not in repr(_rows(conn))
    assert "reads_rule" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("act-unstored")

    created = _with(conn, named)
    assert created["stored"] == "act-unstored"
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
    assert _rows(conn) == [ACT]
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
    assert _rows(conn) == [ACT]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_act ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_action_room_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ACT)
    planted[7] = "other"
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_acts_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ACT)
    planted[8] = 0
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_performs_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ACT)
    planted[9] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_draws_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ACT)
    planted[10] = 1
    before = _plant(conn, planted)
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_different_moves_stand_for_the_same_six_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ACT)
    planted[11] = 1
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


def test_the_same_six_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["acts"] is True
    assert again["performs"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_act SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_act")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
