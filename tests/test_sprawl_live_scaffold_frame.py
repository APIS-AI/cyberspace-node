"""A scaffold frame is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_frame as live  # noqa: E402
import sprawl_scaffold_frame as frame  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    neural: str = "late",
    presented: str = "scaffold",
    composites: int = 1,
    paints_rejected: int = 0,
    draws: int = 0,
) -> tuple[object, ...]:
    return (
        "scaffold_frame",
        "node-1",
        "viewer-1",
        neural,
        presented,
        "shown",
        composites,
        paints_rejected,
        draws,
        1,
        1,
    )


LATE = _row()
MISSING = _row(neural="missing")
WRONG = _row(neural="wrong")
SHOWN_NEURAL = _row(neural="shown", presented="neural")
SHOWN_SCAFFOLD = _row(neural="shown", presented="scaffold")

_COLUMNS = """
    kind, node_id, viewer_id, neural, presented, hud_follows,
    composites, paints_rejected, draws, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "neural": "late",
        "presented": "scaffold",
        "hud_follows": "shown",
        "composites": True,
    }
    fields.update(overrides)
    return live.store_scaffold_frame(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_frame'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_frame
            ORDER BY node_id, viewer_id, neural, presented, hud_follows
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
    original = live.check_scaffold_frame

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_frame = wrapped
    try:
        with pytest.raises(frame.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_frame = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_frame

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_frame = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_frame = original


def test_a_late_frame_presents_the_scaffold() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_frame"
    assert created["stored"] is False
    assert created["neural"] == "late"
    assert created["presented"] == "scaffold"
    assert created["hud_follows"] == "shown"
    assert created["composites"] is True
    assert created["paints_rejected"] is False
    assert created["draws"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [LATE]


def test_a_bad_neural_frame_stays_on_the_scaffold() -> None:
    conn = _private()
    missing = _save(conn, neural="missing")
    assert missing["presented"] == "scaffold"
    wrong = _save(conn, neural="wrong")
    assert wrong["presented"] == "scaffold"
    assert wrong["draws"] is False
    assert _rows(conn) == [MISSING, WRONG]


def test_a_shown_neural_frame_can_be_presented() -> None:
    conn = _private()
    shown = _save(conn, neural="shown", presented="neural")
    assert shown["neural"] == "shown"
    assert shown["presented"] == "neural"
    assert shown["hud_follows"] == "shown"
    assert shown["paints_rejected"] is False
    scaffold = _save(conn, neural="shown", presented="scaffold")
    assert scaffold["presented"] == "scaffold"
    assert scaffold["stored"] is False
    assert _rows(conn) == [SHOWN_NEURAL, SHOWN_SCAFFOLD]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"neural": "late", "presented": "neural"}, "scaffold_frame"),
        ({"neural": "missing", "presented": "neural"}, "scaffold_frame"),
        ({"neural": "wrong", "presented": "neural"}, "scaffold_frame"),
        ({"hud_follows": "neural"}, "hud_follows_shown"),
        ({"composites": False}, "page_composites"),
        ({"composites": 1}, "page_composites"),
        ({"paints_rejected": True}, "rejected_step"),
        ({"paints_rejected": 1}, "rejected_step"),
        ({"draws": True}, "does_not_draw"),
        ({"draws": 1}, "does_not_draw"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"viewer_id": None}, "id_missing"),
        ({"neural": "idle"}, "bad_frame"),
        ({"presented": "pixels"}, "bad_frame"),
        ({"hud_follows": ""}, "hud_follows_shown"),
    )
    for overrides, code in refusals:
        with pytest.raises(frame.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(frame.ObservationError) as bad_store:
        live.store_scaffold_frame(
            None,
            node_id="node-1",
            viewer_id="viewer-1",
            neural="idle",
            presented="scaffold",
            hud_follows="shown",
            composites=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [LATE]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [LATE]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [LATE]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [LATE]


def test_a_missing_composites_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["composites"]

    created = _with(conn, drop)
    assert "composites" not in created
    assert _rows(conn) == [LATE]


def test_a_missing_draw_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["draws"]
        del result["paints_rejected"]

    created = _with(conn, drop)
    assert "draws" not in created
    assert _rows(conn) == [LATE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_handoff"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_frame")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_presented_neural_frame_for_a_late_frame_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["presented"] = "neural"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("frame-unstored")

    created = _with(conn, named)
    assert created["stored"] == "frame-unstored"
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
    assert _rows(conn) == [LATE]
    assert "closed" not in repr(_rows(conn))


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_different_draw_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["draws"] = True

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_a_planted_composites_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(LATE)
    planted[6] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_frame ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def test_a_different_hud_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["hud_follows"] = "neural"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn, neural="shown", presented="neural")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, neural="shown", presented="neural")
    assert again["stored"] is False
    assert again["presented"] == "neural"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_frame SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_frame")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
