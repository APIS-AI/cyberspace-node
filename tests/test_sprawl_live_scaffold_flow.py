"""A scaffold flow is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_flow as live  # noqa: E402
import sprawl_scaffold_flow as flow  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    viewer_id: str = "viewer-1",
    from_frame: str = "frame-1",
    to_frame: str = "frame-2",
    fills: int = 0,
    rejected: int = 0,
) -> tuple[object, ...]:
    return (
        "scaffold_flow",
        "node-1",
        viewer_id,
        from_frame,
        to_frame,
        fills,
        rejected,
        0,
        0,
        0,
        0,
        1,
        1,
    )


STILL = _row()
FILL = _row(fills=1)
REJECTED = _row(rejected=1)
OTHER_END = _row(to_frame="frame-3")
OTHER = _row(viewer_id="viewer-2")

_COLUMNS = """
    kind, node_id, viewer_id, from_frame, to_frame, fills, rejected,
    replaces_position, stores_fill, measured, draws, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "from_frame": "frame-1",
        "to_frame": "frame-2",
        "fills": False,
    }
    fields.update(overrides)
    return live.store_scaffold_flow(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_flow'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_flow
            ORDER BY node_id, viewer_id, from_frame, to_frame, fills, rejected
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
    original = live.check_scaffold_flow

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_flow = wrapped
    try:
        with pytest.raises(flow.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_flow = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_flow

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_flow = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_flow = original


def test_no_fill_leaves_the_position_alone() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_flow"
    assert created["stored"] is False
    assert created["fills"] is False
    assert created["rejected"] is False
    assert created["replaces_position"] is False
    assert created["stores_fill"] is False
    assert created["measured"] is False
    assert created["draws"] is False
    assert created["from_frame"] == "frame-1"
    assert created["to_frame"] == "frame-2"
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [STILL]


def test_a_fill_and_a_rejected_step_are_other_rows() -> None:
    conn = _private()
    still = _save(conn)
    filled = _save(conn, fills=True)
    rejected = _save(conn, fills=False, rejected=True)
    other_end = _save(conn, to_frame="frame-3")
    other = _save(conn, viewer_id="viewer-2")
    assert still["fills"] is False
    assert still["rejected"] is False
    assert filled["fills"] is True
    assert filled["rejected"] is False
    assert filled["replaces_position"] is False
    assert filled["stored"] is False
    assert rejected["fills"] is False
    assert rejected["rejected"] is True
    assert rejected["draws"] is False
    assert rejected["stored"] is False
    assert other_end["to_frame"] == "frame-3"
    assert other_end["fills"] is False
    assert other["viewer_id"] == "viewer-2"
    assert other["fills"] is False
    assert other["draws"] is False
    assert _rows(conn) == [STILL, REJECTED, FILL, OTHER_END, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"to_frame": "frame-1"}, "same_frame"),
        ({"fills": True, "rejected": True}, "rejected_step"),
        ({"replaces_position": True}, "not_the_position"),
        ({"replaces_position": "yes"}, "not_the_position"),
        ({"stores_fill": True}, "not_stored"),
        ({"stores_fill": 1}, "not_stored"),
        ({"rate_from": 60}, "unmeasured"),
        ({"rate_to": 120}, "unmeasured"),
        ({"rate_from": 60, "rate_to": 120}, "unmeasured"),
        ({"draws": True}, "does_not_draw"),
        ({"draws": 1}, "does_not_draw"),
        ({"fills": "yes"}, "bad_fill"),
        ({"fills": 1}, "bad_fill"),
        ({"rejected": "no"}, "bad_fill"),
        ({"rejected": None}, "bad_fill"),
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
        ({"from_frame": ""}, "id_missing"),
        ({"from_frame": _Text("frame-1")}, "id_missing"),
        ({"from_frame": None}, "id_missing"),
        ({"to_frame": ""}, "id_missing"),
        ({"to_frame": _Text("frame-2")}, "id_missing"),
        ({"to_frame": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(flow.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(flow.ObservationError) as bad_store:
        live.store_scaffold_flow(
            None,
            node_id="node-1",
            viewer_id="flow-secret",
            from_frame="frame-1",
            to_frame="frame-2",
            fills=False,
            draws=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [STILL]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [STILL]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [STILL]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [STILL]


def test_a_missing_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["replaces_position"]
        del result["stores_fill"]
        del result["measured"]
        del result["draws"]

    created = _with(conn, drop)
    assert "replaces_position" not in created
    assert "stores_fill" not in created
    assert "measured" not in created
    assert "draws" not in created
    assert _rows(conn) == [STILL]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_layout"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_flow")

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


def test_a_bad_frame_is_history_rewrite() -> None:
    conn = _private()

    def missing_from(result: dict[str, object]) -> None:
        del result["from_frame"]

    _mutate(conn, missing_from)

    def empty_from(result: dict[str, object]) -> None:
        result["from_frame"] = ""

    _mutate(conn, empty_from)

    def subclass_from(result: dict[str, object]) -> None:
        result["from_frame"] = _Text("frame-1")

    _mutate(conn, subclass_from)

    def missing_to(result: dict[str, object]) -> None:
        del result["to_frame"]

    _mutate(conn, missing_to)

    def empty_to(result: dict[str, object]) -> None:
        result["to_frame"] = ""

    _mutate(conn, empty_to)

    def subclass_to(result: dict[str, object]) -> None:
        result["to_frame"] = _Text("frame-2")

    _mutate(conn, subclass_to)

    def same(result: dict[str, object]) -> None:
        result["to_frame"] = result["from_frame"]

    _mutate(conn, same)
    assert _tables(conn) == []


def test_a_bad_fill_bit_is_history_rewrite() -> None:
    conn = _private()

    def missing_fills(result: dict[str, object]) -> None:
        del result["fills"]

    _mutate(conn, missing_fills)

    def bad_fills(result: dict[str, object]) -> None:
        result["fills"] = 1

    _mutate(conn, bad_fills)

    def missing_rejected(result: dict[str, object]) -> None:
        del result["rejected"]

    _mutate(conn, missing_rejected)

    def bad_rejected(result: dict[str, object]) -> None:
        result["rejected"] = "no"

    _mutate(conn, bad_rejected)

    def both(result: dict[str, object]) -> None:
        result["fills"] = True
        result["rejected"] = True

    _mutate(conn, both)
    assert _tables(conn) == []


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()

    def position(result: dict[str, object]) -> None:
        result["replaces_position"] = True

    _mutate(conn, position)

    def stored_fill(result: dict[str, object]) -> None:
        result["stores_fill"] = True

    _mutate(conn, stored_fill)

    def measured(result: dict[str, object]) -> None:
        result["measured"] = True

    _mutate(conn, measured)

    def draws(result: dict[str, object]) -> None:
        result["draws"] = True

    _mutate(conn, draws)
    assert _tables(conn) == []


def test_a_planted_rate_is_history_rewrite() -> None:
    conn = _private()

    def start(result: dict[str, object]) -> None:
        result["rate_from"] = 60

    _mutate(conn, start)

    def end(result: dict[str, object]) -> None:
        result["rate_to"] = 120

    _mutate(conn, end)
    assert _tables(conn) == []


def test_a_null_rate_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["rate_from"] = None
        result["rate_to"] = None

    created = _with(conn, named)
    assert created["fills"] is False
    assert _rows(conn) == [STILL]
    assert "rate_from" not in repr(_rows(conn))
    assert "rate_to" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("flow-unstored")

    created = _with(conn, named)
    assert created["stored"] == "flow-unstored"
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
    assert _rows(conn) == [STILL]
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
    assert _rows(conn) == [STILL]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_flag_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(STILL)
    planted[7] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_flow ({_COLUMNS})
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


def test_the_same_six_do_not_write_again() -> None:
    conn = _private()
    _save(conn, fills=True)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, fills=True)
    assert again["stored"] is False
    assert again["fills"] is True
    assert again["rejected"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_flow SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_flow")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
