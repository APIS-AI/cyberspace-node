"""A scaffold profile is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_profile as live  # noqa: E402
import sprawl_scaffold_profile as profile  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    gpu_count: int = 1,
    presented: str = "neural",
    evicted: str | None = None,
    scaffold_on: int = 1,
    paint_required: int = 0,
    requires_two: int = 0,
    unmeasured: int = 1,
    installed: int = 1,
    beside_client: int = 1,
    in_sandbox: int = 0,
    measured: int = 1,
    paints: int = 0,
) -> tuple[object, ...]:
    return (
        "scaffold_profile",
        "node-1",
        "viewer-1",
        gpu_count,
        presented,
        evicted,
        scaffold_on,
        paint_required,
        requires_two,
        unmeasured,
        installed,
        beside_client,
        in_sandbox,
        measured,
        paints,
        1,
        1,
    )


ONE = _row()
NONE = _row(gpu_count=0, presented="scaffold")
SCAFFOLD = _row(presented="scaffold")
TWO = _row(gpu_count=2)
CRASH = _row(presented="scaffold", evicted="crash")

_COLUMNS = """
    kind, node_id, viewer_id, gpu_count, presented, evicted,
    scaffold_on, paint_required, requires_two, unmeasured,
    installed, beside_client, in_sandbox, measured, paints,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "gpu_count": 1,
        "presented": "neural",
        "installed": True,
        "beside_client": True,
        "measured": True,
    }
    fields.update(overrides)
    return live.store_scaffold_profile(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_profile'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_profile
            ORDER BY node_id, viewer_id, gpu_count, presented, evicted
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
    original = live.check_scaffold_profile

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_profile = wrapped
    try:
        with pytest.raises(profile.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_profile = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_profile

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_profile = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_profile = original


def test_one_gpu_can_present_the_paint() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_profile"
    assert created["stored"] is False
    assert created["gpu_count"] == 1
    assert created["presented"] == "neural"
    assert created["scaffold_on"] is True
    assert created["paint_required"] is False
    assert created["requires_two"] is False
    assert created["unmeasured"] is True
    assert created["installed"] is True
    assert created["beside_client"] is True
    assert created["in_sandbox"] is False
    assert created["measured"] is True
    assert created["paints"] is False
    assert created["evicted"] is None
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [ONE]
    assert _tables(conn) == ["live_scaffold_profile"]


def test_no_gpu_still_shows_the_room() -> None:
    conn = _private()
    created = _save(conn, gpu_count=0, presented="scaffold")
    assert created["gpu_count"] == 0
    assert created["presented"] == "scaffold"
    assert created["scaffold_on"] is True
    assert created["paints"] is False
    assert _rows(conn) == [NONE]


@pytest.mark.parametrize("reason", ["crash", "timeout", "vram", "heavy", "missing"])
def test_an_eviction_falls_back_to_the_scaffold(reason: str) -> None:
    conn = _private()
    created = _save(conn, evicted=reason, presented="scaffold")
    assert created["evicted"] == reason
    assert created["presented"] == "scaffold"
    assert created["paints"] is False
    assert _rows(conn) == [_row(presented="scaffold", evicted=reason)]


def test_two_cards_are_not_a_requirement() -> None:
    conn = _private()
    created = _save(conn, gpu_count=2, presented="neural")
    assert created["gpu_count"] == 2
    assert created["presented"] == "neural"
    assert created["requires_two"] is False
    scaffold = _save(conn, gpu_count=1, presented="scaffold")
    assert scaffold["presented"] == "scaffold"
    assert scaffold["stored"] is False
    assert _rows(conn) == [SCAFFOLD, TWO]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"gpu_count": 0, "presented": "neural"}, "shows_the_room"),
        ({"paint_required": True}, "paint_optional"),
        ({"paint_required": 1}, "paint_optional"),
        ({"requires_two": True}, "not_required"),
        ({"gpu_count": 2, "requires_two": True}, "not_required"),
        ({"contract_vram": True}, "unmeasured"),
        ({"contract_fps": True}, "unmeasured"),
        ({"contract_swap": True}, "unmeasured"),
        ({"contract_vram": 1}, "unmeasured"),
        ({"in_sandbox": True}, "not_the_sandbox"),
        ({"in_sandbox": 1}, "not_the_sandbox"),
        ({"installed": False}, "not_installed"),
        ({"beside_client": False}, "beside_the_client"),
        ({"measured": False}, "client_measures"),
        ({"evicted": "crash", "presented": "neural"}, "falls_back"),
        ({"scaffold_on": False}, "scaffold_on"),
        ({"paints": True}, "does_not_paint"),
        ({"paints": 1}, "does_not_paint"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"viewer_id": None}, "id_missing"),
        ({"gpu_count": -1}, "bad_profile"),
        ({"gpu_count": True}, "bad_profile"),
        ({"presented": "pixels"}, "bad_profile"),
        ({"evicted": "late"}, "bad_profile"),
        ({"evicted": ""}, "bad_profile"),
    )
    for overrides, code in refusals:
        with pytest.raises(profile.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(profile.ObservationError) as bad_store:
        live.store_scaffold_profile(
            None,
            node_id="node-1",
            viewer_id="viewer-1",
            gpu_count=1,
            presented="pixels",
            installed=True,
            beside_client=True,
            measured=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [ONE]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [ONE]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [ONE]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [ONE]


def test_a_missing_scaffold_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["scaffold_on"]
        del result["unmeasured"]
        del result["installed"]
        del result["beside_client"]
        del result["measured"]

    created = _with(conn, drop)
    assert "scaffold_on" not in created
    assert _rows(conn) == [ONE]


def test_a_missing_paint_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["paint_required"]
        del result["requires_two"]
        del result["in_sandbox"]
        del result["paints"]

    created = _with(conn, drop)
    assert "paints" not in created
    assert _rows(conn) == [ONE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_frame"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_profile")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_paint_with_no_gpu_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["gpu_count"] = 0
        result["presented"] = "neural"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_paint_after_an_eviction_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["evicted"] = "crash"
        result["presented"] = "neural"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_measured_contract_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["contract_vram"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_contract_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["contract_fps"] = False

    created = _with(conn, named)
    assert created["contract_fps"] is False
    assert _rows(conn) == [ONE]
    assert "contract_fps" not in repr(_rows(conn))


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("profile-unstored")

    created = _with(conn, named)
    assert created["stored"] == "profile-unstored"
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
    assert _rows(conn) == [ONE]
    assert "closed" not in repr(_rows(conn))


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_different_paint_bit_leaves_the_row() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())

    def named(result: dict[str, object]) -> None:
        result["paints"] = True

    _mutate(conn, named)
    assert "\n".join(conn.iterdump()) == before


def test_a_planted_scaffold_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(ONE)
    planted[6] = 0
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_profile ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def test_a_false_unmeasured_bit_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["unmeasured"] = False

    _mutate(conn, named)
    assert _tables(conn) == []


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn, gpu_count=0, presented="scaffold")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, gpu_count=0, presented="scaffold")
    assert again["stored"] is False
    assert again["presented"] == "scaffold"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_profile SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_profile")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
