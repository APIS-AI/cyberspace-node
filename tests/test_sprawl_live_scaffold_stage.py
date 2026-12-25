"""A scaffold stage is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_stage as live  # noqa: E402
import sprawl_scaffold_stage as stage  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    viewer_id: str = "viewer-1",
    step: str = "scaffold",
    composites: int = 0,
) -> tuple[object, ...]:
    return (
        "scaffold_stage",
        "node-1",
        viewer_id,
        step,
        composites,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )


NODE_STEP = _row(step="node")
PAGE = _row(step="page", composites=1)
SCAFFOLD = _row()
VIEWPORT = _row(step="viewport")
OTHER = _row(viewer_id="viewer-2", step="viewport")

_COLUMNS = """
    kind, node_id, viewer_id, step, composites,
    returns_frame, returns_mask, writes_position, measured, runs,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "step": "scaffold",
    }
    fields.update(overrides)
    return live.store_scaffold_stage(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_stage'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_stage
            ORDER BY node_id, viewer_id, step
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
    original = live.check_scaffold_stage

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_stage = wrapped
    try:
        with pytest.raises(stage.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_stage = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_stage

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_stage = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_stage = original


def test_the_scaffold_step_stays_on_the_client() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_stage"
    assert created["stored"] is False
    assert created["step"] == "scaffold"
    assert created["composites"] is False
    assert created["returns_frame"] is False
    assert created["returns_mask"] is False
    assert created["writes_position"] is False
    assert created["measured"] is False
    assert created["runs"] is False
    assert created["joins"] is False
    assert "delta_bytes" not in created
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [SCAFFOLD]


def test_each_step_is_its_own_row() -> None:
    conn = _private()
    node = _save(conn, step="node")
    page = _save(conn, step="page", composites=True)
    scaffold = _save(conn)
    viewport = _save(conn, step="viewport")
    other = _save(conn, viewer_id="viewer-2", step="viewport")
    assert node["step"] == "node"
    assert node["composites"] is False
    assert page["step"] == "page"
    assert page["composites"] is True
    assert page["runs"] is False
    assert scaffold["step"] == "scaffold"
    assert viewport["step"] == "viewport"
    assert viewport["writes_position"] is False
    assert other["viewer_id"] == "viewer-2"
    assert other["step"] == "viewport"
    assert _rows(conn) == [NODE_STEP, PAGE, SCAFFOLD, VIEWPORT, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"step": "page"}, "page_composites"),
        ({"composites": True}, "page_composites"),
        ({"composites": 1}, "page_composites"),
        ({"step": "dit"}, "bad_step"),
        ({"step": ""}, "bad_step"),
        ({"step": _Text("scaffold")}, "bad_step"),
        ({"step": None}, "bad_step"),
        ({"returns_frame": True}, "stays_on_the_client"),
        ({"returns_frame": 1}, "stays_on_the_client"),
        ({"returns_mask": True}, "stays_on_the_client"),
        ({"writes_position": True}, "does_not_write"),
        ({"runs": True}, "does_not_run"),
        ({"runs": 1}, "does_not_run"),
        ({"delta_bytes": 100}, "unmeasured"),
        ({"delta_bytes": 0}, "unmeasured"),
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
        with pytest.raises(stage.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(stage.ObservationError) as bad_store:
        live.store_scaffold_stage(
            None,
            node_id="node-1",
            viewer_id="viewer-1",
            step="scaffold",
            runs=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_missing_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["returns_frame"]
        del result["returns_mask"]
        del result["writes_position"]
        del result["measured"]
        del result["runs"]

    created = _with(conn, drop)
    assert "returns_frame" not in created
    assert "runs" not in created
    assert _rows(conn) == [SCAFFOLD]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_cache"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_stage")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_step_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["step"]

    _mutate(conn, missing)

    def named(result: dict[str, object]) -> None:
        result["step"] = "dit"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["step"] = _Text("scaffold")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_missing_composites_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["composites"]

    _mutate(conn, missing)

    def numbered(result: dict[str, object]) -> None:
        result["composites"] = 0

    _mutate(conn, numbered)
    assert _tables(conn) == []


def test_a_planted_composite_on_the_scaffold_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["composites"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_planted_page_that_does_not_composite_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["step"] = "page"
        result["composites"] = False

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_planted_delta_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["delta_bytes"] = 100

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_absent_delta_still_records_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["delta_bytes"] = None

    created = _with(conn, named)
    assert created["delta_bytes"] is None
    assert _rows(conn) == [SCAFFOLD]
    assert "delta_bytes" not in repr(_rows(conn))


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()

    def framed(result: dict[str, object]) -> None:
        result["returns_frame"] = True

    _mutate(conn, framed)

    def running(result: dict[str, object]) -> None:
        result["runs"] = True

    _mutate(conn, running)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("stage-unstored")

    created = _with(conn, named)
    assert created["stored"] == "stage-unstored"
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
    assert _rows(conn) == [SCAFFOLD]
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
    assert _rows(conn) == [SCAFFOLD]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_run_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(SCAFFOLD)
    planted[9] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_stage ({_COLUMNS})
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
    _save(conn, step="page", composites=True)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, step="page", composites=True)
    assert again["stored"] is False
    assert again["composites"] is True
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_stage SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_stage")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
