"""A scaffold layout is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_layout as live  # noqa: E402
import sprawl_scaffold_layout as layout  # noqa: E402


class _Text(str):
    pass


class _Count(int):
    pass


def _row(
    *,
    viewer_id: str = "viewer-1",
    gpu_count: int = 0,
    presented: str = "scaffold",
) -> tuple[object, ...]:
    return (
        "scaffold_layout",
        "node-1",
        viewer_id,
        gpu_count,
        presented,
        0,
        0,
        1,
        1,
    )


ROOM = _row()
PAINT = _row(gpu_count=1, presented="neural")
TWO = _row(gpu_count=2, presented="scaffold")
OTHER = _row(viewer_id="viewer-2")

_COLUMNS = """
    kind, node_id, viewer_id, gpu_count, presented,
    requires_two, assigns, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "gpu_count": 0,
        "presented": "scaffold",
    }
    fields.update(overrides)
    return live.store_scaffold_layout(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_layout'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_layout
            ORDER BY node_id, viewer_id, gpu_count, presented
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
    original = live.check_scaffold_layout

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_layout = wrapped
    try:
        with pytest.raises(layout.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_layout = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_layout

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_layout = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_layout = original


def test_no_card_still_shows_the_room() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_layout"
    assert created["stored"] is False
    assert created["gpu_count"] == 0
    assert created["presented"] == "scaffold"
    assert created["requires_two"] is False
    assert created["assigns"] is False
    assert created["card_index"] is None
    assert created["stage_on_card"] is None
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [ROOM]


def test_one_card_and_two_are_other_rows() -> None:
    conn = _private()
    room = _save(conn)
    paint = _save(conn, gpu_count=1, presented="neural")
    two = _save(conn, gpu_count=2, presented="scaffold")
    other = _save(conn, viewer_id="viewer-2")
    assert room["presented"] == "scaffold"
    assert room["gpu_count"] == 0
    assert paint["gpu_count"] == 1
    assert paint["presented"] == "neural"
    assert paint["assigns"] is False
    assert paint["card_index"] is None
    assert two["gpu_count"] == 2
    assert two["presented"] == "scaffold"
    assert two["requires_two"] is False
    assert other["viewer_id"] == "viewer-2"
    assert other["assigns"] is False
    assert _rows(conn) == [ROOM, PAINT, TWO, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"presented": "neural"}, "shows_the_room"),
        ({"card_index": 0}, "local_note"),
        ({"stage_on_card": "viewport"}, "local_note"),
        ({"card_index": 1, "stage_on_card": "scaffold", "gpu_count": 2, "presented": "neural"}, "local_note"),
        ({"requires_two": True, "gpu_count": 2}, "not_required"),
        ({"requires_two": 1}, "not_required"),
        ({"assigns": True}, "does_not_assign"),
        ({"assigns": 1}, "does_not_assign"),
        ({"gpu_count": -1}, "bad_layout"),
        ({"gpu_count": True}, "bad_layout"),
        ({"gpu_count": "2"}, "bad_layout"),
        ({"presented": "dit"}, "bad_layout"),
        ({"presented": ""}, "bad_layout"),
        ({"presented": _Text("scaffold")}, "bad_layout"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"viewer_id": ""}, "id_missing"),
        ({"viewer_id": _Text("viewer-1")}, "id_missing"),
        ({"viewer_id": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(layout.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(layout.ObservationError) as bad_store:
        live.store_scaffold_layout(
            None,
            node_id="node-1",
            viewer_id="layout-secret",
            gpu_count=0,
            presented="scaffold",
            assigns=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [ROOM]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [ROOM]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [ROOM]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [ROOM]


def test_a_missing_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["requires_two"]
        del result["assigns"]

    created = _with(conn, drop)
    assert "requires_two" not in created
    assert "assigns" not in created
    assert _rows(conn) == [ROOM]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_label"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_layout")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_viewer_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["viewer_id"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["viewer_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["viewer_id"] = _Text("viewer-1")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_count_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["gpu_count"]

    _mutate(conn, missing)

    def flagged(result: dict[str, object]) -> None:
        result["gpu_count"] = True

    _mutate(conn, flagged)

    def negative(result: dict[str, object]) -> None:
        result["gpu_count"] = -1

    _mutate(conn, negative)

    def subclass(result: dict[str, object]) -> None:
        result["gpu_count"] = _Count(1)

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_presented_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["presented"]

    _mutate(conn, missing)

    def subclass(result: dict[str, object]) -> None:
        result["presented"] = _Text("scaffold")

    _mutate(conn, subclass)

    def unknown(result: dict[str, object]) -> None:
        result["presented"] = "dit"

    _mutate(conn, unknown)

    def empty(result: dict[str, object]) -> None:
        result["presented"] = ""

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_paint_with_no_card_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["presented"] = "neural"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()

    def required(result: dict[str, object]) -> None:
        result["requires_two"] = True

    _mutate(conn, required)

    def assigned(result: dict[str, object]) -> None:
        result["assigns"] = True

    _mutate(conn, assigned)
    assert _tables(conn) == []


def test_a_planted_card_is_history_rewrite() -> None:
    conn = _private()

    def indexed(result: dict[str, object]) -> None:
        result["card_index"] = 0

    _mutate(conn, indexed)

    def staged(result: dict[str, object]) -> None:
        result["stage_on_card"] = "viewport"

    _mutate(conn, staged)
    assert _tables(conn) == []


def test_a_null_card_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["card_index"] = None
        result["stage_on_card"] = None

    created = _with(conn, named)
    assert created["card_index"] is None
    assert created["stage_on_card"] is None
    assert _rows(conn) == [ROOM]
    assert "card_index" not in repr(_rows(conn))
    assert "stage_on_card" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("layout-unstored")

    created = _with(conn, named)
    assert created["stored"] == "layout-unstored"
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
    assert _rows(conn) == [ROOM]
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
    assert _rows(conn) == [ROOM]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_flag_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ROOM)
    planted[5] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_layout ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def test_the_same_four_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["gpu_count"] == 0
    assert again["presented"] == "scaffold"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_layout SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_layout")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
