"""A stream write is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_stream_write as live  # noqa: E402
import sprawl_stream_write as write  # noqa: E402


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
    plugin_id: str = "plugin-1",
    body_id: str = "body-1",
    room_id: str | None = "room-1",
    position_x: bytes | None = None,
    position_y: bytes | None = None,
    position_z: bytes | None = None,
    carried: int = 1,
    committed_by: str = "node",
    commits: int = 0,
) -> tuple[object, ...]:
    return (
        "stream_write",
        "node-1",
        plugin_id,
        body_id,
        _i(1) if position_x is None else position_x,
        _i(2) if position_y is None else position_y,
        _i(3) if position_z is None else position_z,
        room_id,
        carried,
        committed_by,
        commits,
        1,
        1,
    )


WRITE = _row()
FLOAT_WRITE = _row(
    position_x=_f(1.0),
    position_y=_f(2.0),
    position_z=_f(3.0),
)
PARTIAL = _row(position_x=_f(1.0))
QUIET = _row(room_id=None)
OTHER_PLUGIN = _row(plugin_id="plugin-2")
OTHER_BODY = _row(body_id="body-2")

_COLUMNS = """
    kind, node_id, plugin_id, body_id,
    position_x, position_y, position_z, room_id,
    carried, committed_by, commits, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "plugin_id": "plugin-1",
        "body_id": "body-1",
        "room_id": "room-1",
        "position_x": 1,
        "position_y": 2,
        "position_z": 3,
        "carried_x": 1,
        "carried_y": 2,
        "carried_z": 3,
        "granted": True,
        "carried": True,
    }
    fields.update(overrides)
    return live.store_stream_write(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_stream_write'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_stream_write
            ORDER BY node_id, plugin_id, body_id,
                position_x, position_y, position_z, room_id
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
    original = live.check_stream_write

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_write = wrapped
    try:
        with pytest.raises(write.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_stream_write = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_stream_write

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_stream_write = wrapped
    try:
        return _save(conn)
    finally:
        live.check_stream_write = original


def test_the_node_commits_and_the_stream_carries_it() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "stream_write"
    assert created["stored"] is False
    assert created["carried"] is True
    assert created["commits"] is False
    assert created["committed_by"] == "node"
    assert created["joins"] is False
    assert created["position_x"] == 1
    assert created["position_z"] == 3
    assert created["plugin_id"] == "plugin-1"
    assert "granted" not in created
    assert "carried_x" not in created
    assert "carried_y" not in created
    assert "carried_z" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [WRITE]


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(
        conn,
        position_x=1.0,
        position_y=2.0,
        position_z=3.0,
        carried_x=1.0,
        carried_y=2.0,
        carried_z=3.0,
    )
    partial = _save(conn, position_x=1.0, carried_x=1.0)
    other = _save(conn, plugin_id="plugin-2")
    body = _save(conn, body_id="body-2")
    assert whole["position_x"] == 1
    assert floated["position_x"] == 1.0
    assert floated["position_z"] == 3.0
    assert floated["carried"] is True
    assert partial["position_x"] == 1.0
    assert partial["position_y"] == 2
    assert other["plugin_id"] == "plugin-2"
    assert body["body_id"] == "body-2"
    assert body["commits"] is False
    assert _rows(conn) == [
        FLOAT_WRITE,
        PARTIAL,
        WRITE,
        OTHER_BODY,
        OTHER_PLUGIN,
    ]


def test_a_null_room_is_another_row() -> None:
    conn = _private()
    named = _save(conn)
    quiet = _save(conn, room_id=None)
    assert named["room_id"] == "room-1"
    assert quiet["room_id"] is None
    assert quiet["committed_by"] == "node"
    assert quiet["stored"] is False
    again = _save(conn, room_id=None)
    assert again["stored"] is False
    assert _rows(conn) == [QUIET, WRITE]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"position_x": float("nan")}, "id_missing"),
        ({"position_y": float("inf")}, "id_missing"),
        ({"position_z": True}, "id_missing"),
        ({"position_x": "1"}, "id_missing"),
        ({"position_x": _Whole(1)}, "id_missing"),
        ({"position_x": None}, "id_missing"),
        ({"carried_z": float("-inf")}, "id_missing"),
        ({"granted": False}, "grant_required"),
        ({"granted": None}, "grant_required"),
        ({"granted": 1}, "grant_required"),
        ({"committed_by": "plugin"}, "not_node"),
        ({"committed_by": ""}, "not_node"),
        ({"committed_by": None}, "not_node"),
        ({"committed_by": 1}, "not_node"),
        ({"committed_by": _Text("plugin")}, "not_node"),
        ({"carried": False}, "not_carried"),
        ({"carried": None}, "not_carried"),
        ({"carried": 1}, "not_carried"),
        ({"carried_x": 9}, "stream_mismatch"),
        ({"carried_z": 4}, "stream_mismatch"),
        ({"commits": True}, "does_not_commit"),
        ({"commits": 1}, "does_not_commit"),
        ({"commits": "no"}, "does_not_commit"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"plugin_id": ""}, "id_missing"),
        ({"plugin_id": None}, "id_missing"),
        ({"plugin_id": _Text("plugin-1")}, "id_missing"),
        ({"body_id": ""}, "id_missing"),
        ({"body_id": None}, "id_missing"),
        ({"body_id": _Text("body-1")}, "id_missing"),
        ({"room_id": ""}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
        ({"room_id": 1}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(write.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(write.ObservationError) as bad_store:
        live.store_stream_write(
            None,
            node_id="node-1",
            plugin_id="write-secret",
            body_id="body-1",
            room_id="room-1",
            position_x=1,
            position_y=2,
            position_z=3,
            carried_x=1,
            carried_y=2,
            carried_z=3,
            granted=True,
            carried=True,
            commits=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_string_subclass_of_node_still_records_as_node() -> None:
    conn = _private()
    created = _save(conn, committed_by=_Text("node"))
    assert created["committed_by"] == "node"
    assert type(created["committed_by"]) is str
    assert _rows(conn) == [WRITE]


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [WRITE]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [WRITE]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [WRITE]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [WRITE]


def test_a_missing_carried_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["carried"]

    created = _with(conn, drop)
    assert "carried" not in created
    assert _rows(conn) == [WRITE]


def test_a_missing_committed_by_still_records_as_node() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["committed_by"]

    created = _with(conn, drop)
    assert "committed_by" not in created
    assert _rows(conn) == [WRITE]


def test_a_missing_commits_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["commits"]

    created = _with(conn, drop)
    assert "commits" not in created
    assert _rows(conn) == [WRITE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "stream_tick"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("stream_write")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()
    for field in ("node_id", "plugin_id", "body_id"):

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


def test_a_measure_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["position_x"] = "1"

    _mutate(conn, named)

    def flagged(result: dict[str, object]) -> None:
        result["position_y"] = True

    _mutate(conn, flagged)

    def infinite(result: dict[str, object]) -> None:
        result["position_z"] = float("nan")

    _mutate(conn, infinite)

    def missing(result: dict[str, object]) -> None:
        del result["position_x"]

    _mutate(conn, missing)
    assert _tables(conn) == []


def test_a_false_carried_is_history_rewrite() -> None:
    conn = _private()

    def flagged(result: dict[str, object]) -> None:
        result["carried"] = False

    _mutate(conn, flagged)

    def counted(result: dict[str, object]) -> None:
        result["carried"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_committed_by_that_is_not_node_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["committed_by"] = "plugin"

    _mutate(conn, named)

    def empty(result: dict[str, object]) -> None:
        result["committed_by"] = ""

    _mutate(conn, empty)

    def counted(result: dict[str, object]) -> None:
        result["committed_by"] = 1

    _mutate(conn, counted)

    def subclass(result: dict[str, object]) -> None:
        result["committed_by"] = _Text("node")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_true_commits_is_history_rewrite() -> None:
    conn = _private()

    def flagged(result: dict[str, object]) -> None:
        result["commits"] = True

    _mutate(conn, flagged)

    def counted(result: dict[str, object]) -> None:
        result["commits"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_planted_grant_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["granted"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_grant_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["granted"] = None

    created = _with(conn, named)
    assert created["granted"] is None
    assert _rows(conn) == [WRITE]
    assert "granted" not in repr(_rows(conn))


def test_a_planted_carried_position_is_history_rewrite() -> None:
    conn = _private()
    for field in ("carried_x", "carried_y", "carried_z"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = 1

        _mutate(conn, named)
    assert _tables(conn) == []


def test_a_null_carried_position_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["carried_x"] = None
        result["carried_y"] = None
        result["carried_z"] = None

    created = _with(conn, named)
    assert created["carried_x"] is None
    assert created["carried_y"] is None
    assert created["carried_z"] is None
    assert _rows(conn) == [WRITE]
    assert "carried_x" not in repr(_rows(conn))
    assert "carried_y" not in repr(_rows(conn))
    assert "carried_z" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("write-unstored")

    created = _with(conn, named)
    assert created["stored"] == "write-unstored"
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
    assert _rows(conn) == [WRITE]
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
    assert _rows(conn) == [WRITE]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_carried_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WRITE)
    planted[8] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_write ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_committed_by_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WRITE)
    planted[9] = "plugin"
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_write ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    before = "\n".join(conn.iterdump())
    _mutate(conn, lambda result: None)
    assert "\n".join(conn.iterdump()) == before
    assert _rows(conn) == [tuple(planted)]


def test_a_planted_commits_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WRITE)
    planted[10] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_stream_write ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
    assert again["carried"] is True
    assert again["commits"] is False
    assert again["committed_by"] == "node"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_stream_write SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_stream_write")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
