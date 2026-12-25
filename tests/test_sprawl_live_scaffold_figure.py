"""A scaffold figure is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_figure as live  # noqa: E402
import sprawl_scaffold_figure as figure  # noqa: E402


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
    participant_id: str = "person-1",
    x: bytes | None = None,
    y: bytes | None = None,
    z: bytes | None = None,
    status: str | None = None,
) -> tuple[object, ...]:
    return (
        "scaffold_figure",
        "node-1",
        participant_id,
        _i(1) if x is None else x,
        _i(2) if y is None else y,
        _i(3) if z is None else z,
        status,
        0,
        1,
        1,
    )


PLAIN = _row()
FLOAT_POS = _row(x=_f(1.0), y=_f(2.0), z=_f(3.0))
STATUS = _row(status="here")
OTHER = _row(participant_id="person-2")

_COLUMNS = """
    kind, node_id, participant_id, x, y, z, status,
    articulates, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "participant_id": "person-1",
        "x": 1,
        "y": 2,
        "z": 3,
    }
    fields.update(overrides)
    return live.store_scaffold_figure(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_figure'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_figure
            ORDER BY node_id, participant_id, x, y, z, status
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
    original = live.check_scaffold_figure

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_figure = wrapped
    try:
        with pytest.raises(figure.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_figure = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_figure

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_figure = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_figure = original


def test_a_figure_is_an_id_and_a_position() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_figure"
    assert created["stored"] is False
    assert created["status"] is None
    assert created["articulates"] is False
    assert created["joins"] is False
    assert created["x"] == 1
    assert created["z"] == 3
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [PLAIN]


def test_a_short_status_is_its_own_row() -> None:
    conn = _private()
    plain = _save(conn)
    labeled = _save(conn, status="here")
    other = _save(conn, participant_id="person-2")
    assert plain["status"] is None
    assert labeled["status"] == "here"
    assert labeled["articulates"] is False
    assert other["participant_id"] == "person-2"
    assert other["status"] is None
    assert _rows(conn) == [PLAIN, STATUS, OTHER]


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn)
    floated = _save(conn, x=1.0, y=2.0, z=3.0)
    assert whole["x"] == 1
    assert floated["x"] == 1.0
    assert floated["status"] is None
    assert _rows(conn) == [FLOAT_POS, PLAIN]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"joints": 15}, "not_on_the_card"),
        ({"movement_mode": "walk"}, "not_on_the_card"),
        ({"yaw": 0}, "not_on_the_card"),
        ({"pitch": 0.0}, "not_on_the_card"),
        ({"look_target": "speaker-1"}, "not_on_the_card"),
        ({"articulates": True}, "does_not_articulate"),
        ({"articulates": 1}, "does_not_articulate"),
        ({"status": ""}, "bad_status"),
        ({"status": "x" * 33}, "bad_status"),
        ({"status": _Text("here")}, "bad_status"),
        ({"x": float("nan")}, "bad_position"),
        ({"y": float("inf")}, "bad_position"),
        ({"z": None}, "bad_position"),
        ({"x": True}, "bad_position"),
        ({"x": _Whole(1)}, "bad_position"),
        ({"z": "3"}, "bad_position"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"participant_id": ""}, "id_missing"),
        ({"participant_id": _Text("person-1")}, "id_missing"),
        ({"participant_id": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(figure.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(figure.ObservationError) as bad_store:
        live.store_scaffold_figure(
            None,
            node_id="node-1",
            participant_id="person-1",
            x=1,
            y=2,
            z=3,
            articulates=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [PLAIN]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [PLAIN]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [PLAIN]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [PLAIN]


def test_a_missing_articulates_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["articulates"]

    created = _with(conn, drop)
    assert "articulates" not in created
    assert _rows(conn) == [PLAIN]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_shell"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_figure")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_coordinate_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["x"] = "1"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_missing_status_is_history_rewrite() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["status"]

    _mutate(conn, drop)

    def empty(result: dict[str, object]) -> None:
        result["status"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["status"] = _Text("here")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_an_articulate_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["articulates"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_joint_on_the_card_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joints"] = 15

    _mutate(conn, named)

    def aimed(result: dict[str, object]) -> None:
        result["look_target"] = "speaker-1"

    _mutate(conn, aimed)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("figure-unstored")

    created = _with(conn, named)
    assert created["stored"] == "figure-unstored"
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
    assert _rows(conn) == [PLAIN]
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
    assert _rows(conn) == [PLAIN]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_articulate_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(PLAIN)
    planted[7] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_figure ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
    _save(conn, status="here")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, status="here")
    assert again["stored"] is False
    assert again["status"] == "here"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_figure SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_figure")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
