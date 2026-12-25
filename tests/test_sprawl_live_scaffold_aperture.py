"""A scaffold aperture is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_aperture as live  # noqa: E402
import sprawl_scaffold_aperture as aperture  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    portal_id: str = "door-1",
    room_id: str = "room-1",
    open_bit: int = 1,
    active_bit: int = 1,
    placed_bit: int = 1,
) -> tuple[object, ...]:
    return (
        "scaffold_aperture",
        "node-1",
        "pair-1",
        portal_id,
        room_id,
        open_bit,
        active_bit,
        placed_bit,
        0,
        0,
        1,
        1,
    )


OPEN = _row()
UNPLACED = _row(room_id="", open_bit=0, active_bit=0, placed_bit=0)
CLOSED = _row(open_bit=0)
OTHER = _row(portal_id="door-2")

_COLUMNS = """
    kind, node_id, portal_pair_id, portal_id, room_id, open, active, placed,
    extrudes, traverses, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "portal_pair_id": "pair-1",
        "portal_id": "door-1",
        "room_id": "room-1",
        "open": True,
        "active": True,
        "placed": True,
    }
    fields.update(overrides)
    return live.store_scaffold_aperture(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_aperture'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_aperture
            ORDER BY node_id, portal_pair_id, portal_id, room_id, open,
                active, placed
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
    original = live.check_scaffold_aperture

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_aperture = wrapped
    try:
        with pytest.raises(aperture.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_aperture = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_aperture

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_aperture = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_aperture = original


def test_a_placed_end_names_its_room() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_aperture"
    assert created["stored"] is False
    assert created["room_id"] == "room-1"
    assert created["open"] is True
    assert created["active"] is True
    assert created["placed"] is True
    assert created["extrudes"] is False
    assert created["traverses"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [OPEN]


def test_an_unplaced_end_keeps_an_empty_room() -> None:
    conn = _private()
    open_end = _save(conn)
    unplaced = _save(
        conn,
        room_id="",
        open=False,
        active=False,
        placed=False,
    )
    closed = _save(conn, open=False)
    other = _save(conn, portal_id="door-2")
    assert open_end["placed"] is True
    assert unplaced["room_id"] == ""
    assert unplaced["placed"] is False
    assert unplaced["open"] is False
    assert unplaced["extrudes"] is False
    assert closed["open"] is False
    assert closed["placed"] is True
    assert closed["room_id"] == "room-1"
    assert other["portal_id"] == "door-2"
    assert other["traverses"] is False
    assert _rows(conn) == [UNPLACED, CLOSED, OPEN, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"shape": "rectangle"}, "not_on_the_card"),
        ({"shape": ""}, "not_on_the_card"),
        ({"extrudes": True}, "does_not_extrude"),
        ({"extrudes": 1}, "does_not_extrude"),
        ({"traverses": True}, "does_not_traverse"),
        ({"traverses": 1}, "does_not_traverse"),
        ({"joins": True}, "does_not_join"),
        ({"open": "yes"}, "bad_aperture"),
        ({"active": 1}, "bad_aperture"),
        ({"placed": None}, "bad_aperture"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"portal_pair_id": ""}, "id_missing"),
        ({"portal_pair_id": None}, "id_missing"),
        ({"portal_id": ""}, "id_missing"),
        ({"portal_id": _Text("door-1")}, "id_missing"),
        ({"room_id": None}, "id_missing"),
        ({"room_id": _Text("room-1")}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(aperture.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(aperture.ObservationError) as bad_store:
        live.store_scaffold_aperture(
            None,
            node_id="node-1",
            portal_pair_id="pair-1",
            portal_id="door-1",
            room_id="room-1",
            open=True,
            active=True,
            placed=True,
            extrudes=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [OPEN]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert created["placed"] is True
    assert _rows(conn) == [OPEN]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [OPEN]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [OPEN]


def test_a_missing_motion_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["extrudes"]
        del result["traverses"]

    created = _with(conn, drop)
    assert "extrudes" not in created
    assert "traverses" not in created
    assert _rows(conn) == [OPEN]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_object"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_aperture")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_room_that_is_not_plain_text_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["room_id"]

    _mutate(conn, missing)

    def subclass(result: dict[str, object]) -> None:
        result["room_id"] = _Text("room-1")

    _mutate(conn, subclass)

    def numbered(result: dict[str, object]) -> None:
        result["room_id"] = None

    _mutate(conn, numbered)
    assert _tables(conn) == []


def test_a_flag_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["open"]

    _mutate(conn, missing)

    def counted(result: dict[str, object]) -> None:
        result["placed"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_shape_on_the_card_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["shape"] = "rectangle"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_extrude_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["extrudes"] = True

    _mutate(conn, named)

    def walked(result: dict[str, object]) -> None:
        result["traverses"] = True

    _mutate(conn, walked)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("aperture-unstored")

    created = _with(conn, named)
    assert created["stored"] == "aperture-unstored"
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
    assert _rows(conn) == [OPEN]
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
    assert _rows(conn) == [OPEN]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_extrude_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(OPEN)
    planted[8] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_aperture ({_COLUMNS})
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
    _save(conn, room_id="", open=False, active=False, placed=False)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, room_id="", open=False, active=False, placed=False)
    assert again["stored"] is False
    assert again["room_id"] == ""
    assert again["placed"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_aperture SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_aperture")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
