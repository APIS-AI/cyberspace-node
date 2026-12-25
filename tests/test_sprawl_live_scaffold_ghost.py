"""A scaffold ghost is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import struct
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_ghost as live  # noqa: E402
import sprawl_scaffold_ghost as ghost  # noqa: E402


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
    body_id: str = "body-1",
    px: bytes | None = None,
    py: bytes | None = None,
    pz: bytes | None = None,
    gx: bytes | None = None,
    gy: bytes | None = None,
    gz: bytes | None = None,
    conflict: int = 1,
    yields: int = 1,
) -> tuple[object, ...]:
    return (
        "scaffold_ghost",
        "node-1",
        body_id,
        _i(1) if px is None else px,
        _i(2) if py is None else py,
        _i(3) if pz is None else pz,
        _i(4) if gx is None else gx,
        _i(2) if gy is None else gy,
        _i(3) if gz is None else gz,
        conflict,
        yields,
        "hard",
        0,
        0,
        1,
        1,
    )


CONFLICT = _row()
AGREE = _row(gx=_i(1), gy=_i(2), gz=_i(3), conflict=0, yields=0)
FLOAT_AGREE = _row(
    px=_f(1.0),
    py=_f(2.0),
    pz=_f(3.0),
    gx=_f(1.0),
    gy=_f(2.0),
    gz=_f(3.0),
    conflict=0,
    yields=0,
)
TIED = _row(
    gx=_f(1.0),
    gy=_f(2.0),
    gz=_f(3.0),
    conflict=0,
    yields=0,
)
OTHER = _row(body_id="body-2")

_COLUMNS = """
    kind, node_id, body_id, position_x, position_y, position_z,
    ghost_x, ghost_y, ghost_z, conflict, yields, presented,
    overwrites, draws, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "body_id": "body-1",
        "hard_x": 1,
        "hard_y": 2,
        "hard_z": 3,
        "ghost_x": 4,
        "ghost_y": 2,
        "ghost_z": 3,
        "yields": True,
    }
    fields.update(overrides)
    return live.store_scaffold_ghost(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_ghost'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_ghost
            ORDER BY node_id, body_id, position_x, position_y, position_z,
                ghost_x, ghost_y, ghost_z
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
    original = live.check_scaffold_ghost

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_ghost = wrapped
    try:
        with pytest.raises(ghost.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_ghost = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_ghost

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_ghost = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_ghost = original


def test_a_conflict_presents_the_hard_position() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_ghost"
    assert created["stored"] is False
    assert created["conflict"] is True
    assert created["yields"] is True
    assert created["presented"] == "hard"
    assert created["position_x"] == 1
    assert created["ghost_x"] == 4
    assert created["overwrites"] is False
    assert created["draws"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [CONFLICT]


def test_an_agreement_does_not_yield() -> None:
    conn = _private()
    created = _save(
        conn,
        ghost_x=1,
        ghost_y=2,
        ghost_z=3,
        yields=False,
    )
    assert created["conflict"] is False
    assert created["yields"] is False
    assert created["presented"] == "hard"
    assert _rows(conn) == [AGREE]


def test_an_int_and_the_same_float_are_different_rows() -> None:
    conn = _private()
    whole = _save(conn, ghost_x=1, ghost_y=2, ghost_z=3, yields=False)
    floated = _save(
        conn,
        hard_x=1.0,
        hard_y=2.0,
        hard_z=3.0,
        ghost_x=1.0,
        ghost_y=2.0,
        ghost_z=3.0,
        yields=False,
    )
    tied = _save(conn, ghost_x=1.0, ghost_y=2.0, ghost_z=3.0, yields=False)
    other = _save(conn, body_id="body-2")
    assert whole["position_x"] == 1
    assert floated["position_x"] == 1.0
    assert floated["conflict"] is False
    assert tied["conflict"] is False
    assert tied["ghost_x"] == 1.0
    assert other["body_id"] == "body-2"
    assert other["yields"] is True
    assert _rows(conn) == [FLOAT_AGREE, TIED, AGREE, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"yields": False}, "ghost_yields"),
        ({"yields": 1}, "ghost_yields"),
        ({"ghost_x": 1, "ghost_y": 2, "ghost_z": 3, "yields": True}, "no_conflict"),
        ({"ghost_x": 1.0, "ghost_y": 2.0, "ghost_z": 3.0, "yields": True}, "no_conflict"),
        ({"presented": "ghost"}, "ghost_yields"),
        ({"presented": _Text("hard")}, "ghost_yields"),
        ({"presented": ""}, "ghost_yields"),
        ({"overwrites": True}, "does_not_overwrite"),
        ({"overwrites": 1}, "does_not_overwrite"),
        ({"stores": True}, "not_stored"),
        ({"stores": 1}, "not_stored"),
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
        ({"body_id": ""}, "id_missing"),
        ({"body_id": _Text("body-1")}, "id_missing"),
        ({"body_id": None}, "id_missing"),
        ({"hard_x": None}, "id_missing"),
        ({"hard_x": True}, "id_missing"),
        ({"hard_x": _Whole(1)}, "id_missing"),
        ({"hard_x": float("nan")}, "id_missing"),
        ({"ghost_z": float("inf")}, "id_missing"),
        ({"ghost_x": "4"}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(ghost.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(ghost.ObservationError) as bad_store:
        live.store_scaffold_ghost(
            None,
            node_id="node-1",
            body_id="body-1",
            hard_x=1,
            hard_y=2,
            hard_z=3,
            ghost_x=4,
            ghost_y=2,
            ghost_z=3,
            yields=True,
            overwrites=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [CONFLICT]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [CONFLICT]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [CONFLICT]


def test_a_missing_yield_still_records_the_difference() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["conflict"]
        del result["yields"]
        del result["presented"]
        del result["overwrites"]
        del result["draws"]

    created = _with(conn, drop)
    assert "yields" not in created
    assert "presented" not in created
    assert _rows(conn) == [CONFLICT]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_overlay"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_ghost")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_coordinate_that_is_not_a_number_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["position_x"] = "1"

    _mutate(conn, named)

    def flagged(result: dict[str, object]) -> None:
        result["ghost_x"] = True

    _mutate(conn, flagged)
    assert _tables(conn) == []


def test_a_yield_that_hides_the_difference_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["yields"] = False

    _mutate(conn, named)

    def hidden(result: dict[str, object]) -> None:
        result["conflict"] = False

    _mutate(conn, hidden)
    assert _tables(conn) == []


def test_a_presented_ghost_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["presented"] = "ghost"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["presented"] = _Text("hard")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_an_overwrite_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["overwrites"] = True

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
        result["stored"] = _Text("ghost-unstored")

    created = _with(conn, named)
    assert created["stored"] == "ghost-unstored"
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
    assert _rows(conn) == [CONFLICT]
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
    assert _rows(conn) == [CONFLICT]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_yield_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(CONFLICT)
    planted[9] = 0
    planted[10] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_ghost ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
    _save(conn, ghost_x=1.0, ghost_y=2.0, ghost_z=3.0, yields=False)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, ghost_x=1.0, ghost_y=2.0, ghost_z=3.0, yields=False)
    assert again["stored"] is False
    assert again["conflict"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_ghost SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_ghost")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
