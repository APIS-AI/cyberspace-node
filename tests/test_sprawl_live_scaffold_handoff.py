"""A scaffold handoff is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_handoff as live  # noqa: E402
import sprawl_scaffold_handoff as handoff  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    asked_width: int = 1280,
    asked_height: int = 720,
    primitive_count: int = 4,
    id_width: int = 1024,
    viewport: str = "wireframe",
    grid_width: int | None = None,
    grid_height: int | None = None,
    resamples: int = 0,
) -> tuple[object, ...]:
    return (
        "scaffold_handoff",
        "node-1",
        "view-1",
        "prim-1",
        asked_width,
        asked_height,
        primitive_count,
        id_width,
        viewport,
        grid_width,
        grid_height,
        resamples,
        0,
        0,
        0,
        0,
        1,
        1,
    )


WIRE = _row()
NEURAL = _row(
    asked_width=864,
    asked_height=480,
    viewport="matrix_game",
    grid_width=30,
    grid_height=54,
    resamples=1,
)
UINT8 = _row(primitive_count=255, id_width=255)
WIDE = _row(primitive_count=256, id_width=1000)

_COLUMNS = """
    kind, node_id, viewport_id, primitive_id,
    asked_width, asked_height, primitive_count, id_width, viewport,
    grid_width, grid_height, resamples,
    fixes_grid, mask_on_scaffold, changes_scaffold, rasterizes,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewport_id": "view-1",
        "primitive_id": "prim-1",
        "asked_width": 1280,
        "asked_height": 720,
        "primitive_count": 4,
        "id_width": 1024,
        "viewport": "wireframe",
    }
    fields.update(overrides)
    return live.store_scaffold_handoff(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_handoff'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_handoff
            ORDER BY
                node_id,
                viewport_id,
                primitive_id,
                viewport,
                asked_width,
                asked_height,
                primitive_count,
                id_width,
                grid_width,
                grid_height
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
    original = live.check_scaffold_handoff

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_handoff = wrapped
    try:
        with pytest.raises(handoff.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_handoff = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_handoff

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_handoff = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_handoff = original


def test_a_wireframe_desk_is_stored_and_does_not_resample() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_handoff"
    assert created["viewport"] == "wireframe"
    assert created["resamples"] is False
    assert created["fixes_grid"] is False
    assert created["rasterizes"] is False
    assert created["stored"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [WIRE]
    assert _tables(conn) == ["live_scaffold_handoff"]


def test_a_neural_viewport_resamples_into_its_own_grid() -> None:
    conn = _private()
    created = _save(
        conn,
        viewport="matrix_game",
        asked_width=864,
        asked_height=480,
        grid_width=30,
        grid_height=54,
    )
    assert created["resamples"] is True
    assert created["grid_width"] == 30
    assert created["grid_height"] == 54
    assert created["fixes_grid"] is False
    assert created["mask_on_scaffold"] is False
    assert _rows(conn) == [NEURAL]


def test_wide_ids_and_a_uint8_cap_are_different_rows() -> None:
    conn = _private()
    wide = _save(conn, primitive_count=256, id_width=1000)
    assert wide["primitive_count"] == 256
    assert wide["id_width"] == 1000
    capped = _save(conn, primitive_count=255, id_width=255)
    assert capped["primitive_count"] == 255
    assert capped["id_width"] == 255
    assert _rows(conn) == [UINT8, WIDE]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"primitive_count": 256, "id_width": 255}, "ids_too_narrow"),
        (
            {"asked_width": 864, "asked_height": 480, "fixes_grid": True},
            "not_the_contract",
        ),
        ({"mask_on_scaffold": True}, "viewport_packs"),
        ({"changes_scaffold": True}, "leaves_the_scaffold"),
        ({"rasterizes": True}, "does_not_rasterize"),
        ({"grid_width": 30}, "bad_grid"),
        ({"grid_width": 30, "grid_height": 0}, "bad_grid"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"viewport_id": _Text("handoff-secret")}, "id_missing"),
        ({"primitive_id": ""}, "id_missing"),
        ({"viewport": ""}, "id_missing"),
        ({"asked_width": 0}, "bad_resolution"),
        ({"asked_height": True}, "bad_resolution"),
        ({"primitive_count": 0}, "bad_count"),
        ({"fixes_grid": 1}, "not_the_contract"),
        ({"rasterizes": 1}, "does_not_rasterize"),
    )
    for overrides, code in refusals:
        with pytest.raises(handoff.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(handoff.ObservationError) as bad_store:
        live.store_scaffold_handoff(
            None,
            node_id="node-1",
            viewport_id="handoff-secret",
            primitive_id="prim-1",
            asked_width=1280,
            asked_height=720,
            primitive_count=4,
            id_width=1024,
            viewport="wireframe",
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []
    dumped = "\n".join(conn.iterdump())
    assert "handoff-secret" not in dumped


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [WIRE]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [WIRE]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [WIRE]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [WIRE]


def test_a_missing_fixed_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["fixes_grid"]

    created = _with(conn, drop)
    assert "fixes_grid" not in created
    assert _rows(conn) == [WIRE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_pose"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_handoff")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("handoff-unstored")

    created = _with(conn, named)
    assert created["stored"] == "handoff-unstored"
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
    assert _rows(conn) == [WIRE]
    assert "closed" not in repr(_rows(conn))


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_different_resamples_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["resamples"] = True

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_a_narrow_id_width_is_history_rewrite() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["id_width"] = 3

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_a_planted_resamples_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WIRE)
    planted[11] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_handoff ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["asked_width"] == 1280
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_handoff SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_handoff")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
