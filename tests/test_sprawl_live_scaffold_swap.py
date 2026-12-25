"""A scaffold swap is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_swap as live  # noqa: E402
import sprawl_scaffold_swap as swap  # noqa: E402


class _Text(str):
    pass


def _row(viewport: str = "wireframe", viewer_id: str = "viewer-1") -> tuple[object, ...]:
    return (
        "scaffold_swap",
        "node-1",
        viewer_id,
        viewport,
        1,
        0,
        0,
        1,
        1,
    )


WIRE = _row()
NEURAL = _row("neural")
LATER = _row("later")
OTHER = _row(viewer_id="viewer-2")

_COLUMNS = """
    kind, node_id, viewer_id, viewport, scaffold_source, writes_node,
    changes_protocol, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "viewport": "wireframe",
    }
    fields.update(overrides)
    return live.store_scaffold_swap(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_swap'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_swap
            ORDER BY node_id, viewer_id, viewport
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
    original = live.check_scaffold_swap

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_swap = wrapped
    try:
        with pytest.raises(swap.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_swap = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_swap

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_swap = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_swap = original


def test_a_wireframe_swap_leaves_the_node_alone() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_swap"
    assert created["stored"] is False
    assert created["viewport"] == "wireframe"
    assert created["scaffold_source"] is True
    assert created["writes_node"] is False
    assert created["changes_protocol"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [WIRE]


def test_each_viewport_is_its_own_row() -> None:
    conn = _private()
    wire = _save(conn)
    neural = _save(conn, viewport="neural")
    later = _save(conn, viewport="later")
    other = _save(conn, viewer_id="viewer-2")
    assert wire["viewport"] == "wireframe"
    assert neural["viewport"] == "neural"
    assert later["viewport"] == "later"
    assert other["viewer_id"] == "viewer-2"
    assert other["scaffold_source"] is True
    assert _rows(conn) == [LATER, NEURAL, WIRE, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"viewport": "node"}, "bad_viewport"),
        ({"viewport": ""}, "bad_viewport"),
        ({"viewport": _Text("wireframe")}, "bad_viewport"),
        ({"viewport": None}, "bad_viewport"),
        ({"scaffold_source": False}, "one_scaffold"),
        ({"scaffold_source": 1}, "one_scaffold"),
        ({"writes_node": True}, "node_untouched"),
        ({"writes_node": 1}, "node_untouched"),
        ({"changes_protocol": True}, "protocol_untouched"),
        ({"changes_protocol": 1}, "protocol_untouched"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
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
        with pytest.raises(swap.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(swap.ObservationError) as bad_store:
        live.store_scaffold_swap(
            None,
            node_id="node-1",
            viewer_id="viewer-1",
            viewport="node",
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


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


def test_a_missing_source_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["scaffold_source"]
        del result["writes_node"]
        del result["changes_protocol"]

    created = _with(conn, drop)
    assert "scaffold_source" not in created
    assert _rows(conn) == [WIRE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_carrier"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_swap")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_viewport_off_the_scaffold_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["viewport"] = "node"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_scaffold_source_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["scaffold_source"] = False

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_write_to_the_node_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["writes_node"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_protocol_change_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["changes_protocol"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("swap-unstored")

    created = _with(conn, named)
    assert created["stored"] == "swap-unstored"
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


def test_a_true_swaps_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["swaps"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_swaps_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["swaps"] = False

    created = _with(conn, named)
    assert created["swaps"] is False
    assert _rows(conn) == [WIRE]
    assert "swaps" not in repr(_rows(conn))


def test_a_planted_write_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(WIRE)
    planted[5] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_swap ({_COLUMNS})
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


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn, viewport="neural")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, viewport="neural")
    assert again["stored"] is False
    assert again["viewport"] == "neural"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_swap SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_swap")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
