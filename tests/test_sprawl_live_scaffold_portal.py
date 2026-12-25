"""A scaffold portal is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_portal as live  # noqa: E402
import sprawl_scaffold_portal as portal  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    standing: int = 1,
    room_current: int = 0,
    prefetch: int = 0,
    has_budget: int = 0,
    loads_destination: int = 0,
    artifact_pointer: str | None = None,
    requires_prefetch: int = 0,
    completes_wrap: int = 0,
    traverses: int = 0,
    fetches: int = 0,
) -> tuple[object, ...]:
    return (
        "scaffold_portal",
        "node-1",
        "viewer-1",
        "door-1",
        "room-1",
        "room-9",
        "room-1",
        standing,
        room_current,
        prefetch,
        has_budget,
        loads_destination,
        artifact_pointer,
        requires_prefetch,
        completes_wrap,
        traverses,
        fetches,
        1,
        1,
    )


DOOR = _row()
CURRENT = _row(standing=0, room_current=1, loads_destination=1)
PREFETCH = _row(prefetch=1, has_budget=1, loads_destination=1)
NAMED = _row(artifact_pointer="sha256:abc")
HELD = _row(standing=0, room_current=1, loads_destination=0)

_COLUMNS = """
    kind, node_id, viewer_id, portal_id, current_room_id,
    destination_room_id, aperture_room_id, standing, room_current,
    prefetch, has_budget, loads_destination, artifact_pointer,
    requires_prefetch, completes_wrap, traverses, fetches,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "portal_id": "door-1",
        "current_room_id": "room-1",
        "destination_room_id": "room-9",
        "aperture_room_id": "room-1",
        "standing": True,
        "room_current": False,
    }
    fields.update(overrides)
    return live.store_scaffold_portal(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_portal'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_portal
            ORDER BY node_id, viewer_id, portal_id, current_room_id,
                destination_room_id, aperture_room_id, standing,
                room_current, prefetch, has_budget, loads_destination,
                artifact_pointer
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
    original = live.check_scaffold_portal

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_portal = wrapped
    try:
        with pytest.raises(portal.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_portal = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_portal

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_portal = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_portal = original


def test_standing_in_the_doorway_shows_the_current_aperture() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_portal"
    assert created["stored"] is False
    assert created["standing"] is True
    assert created["room_current"] is False
    assert created["loads_destination"] is False
    assert created["requires_prefetch"] is False
    assert created["fetches"] is False
    assert created["completes_wrap"] is False
    assert created["traverses"] is False
    assert created["joins"] is False
    assert created["artifact_pointer"] is None
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [DOOR]


def test_a_current_destination_may_load_its_shard() -> None:
    conn = _private()
    loaded = _save(
        conn,
        standing=False,
        room_current=True,
        loads_destination=True,
    )
    assert loaded["loads_destination"] is True
    assert loaded["standing"] is False
    held = _save(conn, standing=False, room_current=True, loads_destination=False)
    assert held["loads_destination"] is False
    assert held["stored"] is False
    assert _rows(conn) == [HELD, CURRENT]


def test_a_budgeted_prefetch_may_load_before_the_room_is_current() -> None:
    conn = _private()
    created = _save(
        conn,
        prefetch=True,
        has_budget=True,
        loads_destination=True,
    )
    assert created["prefetch"] is True
    assert created["has_budget"] is True
    assert created["loads_destination"] is True
    assert created["requires_prefetch"] is False
    assert created["standing"] is True
    quiet = _save(conn, prefetch=True, has_budget=True, loads_destination=False)
    assert quiet["loads_destination"] is False
    assert _rows(conn) == [
        _row(prefetch=1, has_budget=1, loads_destination=0),
        PREFETCH,
    ]


def test_an_artifact_pointer_names_a_shard_and_does_not_fetch() -> None:
    conn = _private()
    created = _save(conn, artifact_pointer="sha256:abc")
    assert created["artifact_pointer"] == "sha256:abc"
    assert created["fetches"] is False
    assert created["completes_wrap"] is False
    bare = _save(conn)
    assert bare["artifact_pointer"] is None
    assert _rows(conn) == [DOOR, NAMED]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"loads_destination": True}, "doorway"),
        (
            {"prefetch": True, "has_budget": False, "loads_destination": True},
            "no_budget",
        ),
        ({"requires_prefetch": True}, "not_required"),
        ({"requires_prefetch": 1}, "not_required"),
        ({"aperture_room_id": "room-9"}, "current_room"),
        ({"destination_room_id": "room-1"}, "same_room"),
        ({"standing": True, "room_current": True}, "bad_portal"),
        (
            {"standing": False, "room_current": False, "loads_destination": True},
            "client_policy",
        ),
        ({"completes_wrap": True}, "does_not_wrap"),
        ({"completes_wrap": 1}, "does_not_wrap"),
        ({"traverses": True}, "does_not_traverse"),
        ({"traverses": 1}, "does_not_traverse"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"portal_id": None}, "id_missing"),
        ({"viewer_id": ""}, "id_missing"),
        ({"current_room_id": ""}, "id_missing"),
        ({"artifact_pointer": ""}, "id_missing"),
        ({"artifact_pointer": _Text("sha256:abc")}, "id_missing"),
        ({"standing": "yes"}, "bad_portal"),
        ({"room_current": 1}, "bad_portal"),
        ({"prefetch": 1}, "bad_portal"),
        ({"has_budget": "yes"}, "bad_portal"),
        ({"loads_destination": 1}, "bad_portal"),
    )
    for overrides, code in refusals:
        with pytest.raises(portal.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(portal.ObservationError) as bad_store:
        live.store_scaffold_portal(
            None,
            node_id="node-1",
            viewer_id="viewer-1",
            portal_id="door-1",
            current_room_id="room-1",
            destination_room_id="room-9",
            aperture_room_id="room-1",
            standing=True,
            room_current=False,
            loads_destination=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [DOOR]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [DOOR]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [DOOR]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [DOOR]


def test_a_missing_fixed_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["requires_prefetch"]
        del result["completes_wrap"]
        del result["traverses"]
        del result["fetches"]

    created = _with(conn, drop)
    assert "fetches" not in created
    assert _rows(conn) == [DOOR]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_profile"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_portal")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_load_while_standing_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["loads_destination"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_the_same_room_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["destination_room_id"] = "room-1"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_an_aperture_from_the_other_room_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["aperture_room_id"] = "room-9"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_standing_in_a_current_destination_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["standing"] = True
        result["room_current"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("portal-unstored")

    created = _with(conn, named)
    assert created["stored"] == "portal-unstored"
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
    assert _rows(conn) == [DOOR]
    assert "closed" not in repr(_rows(conn))


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_true_fetch_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fetches"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_planted_fetch_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(DOOR)
    planted[16] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_portal ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
    _save(conn, artifact_pointer="sha256:abc")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, artifact_pointer="sha256:abc")
    assert again["stored"] is False
    assert again["fetches"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_portal SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_portal")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
