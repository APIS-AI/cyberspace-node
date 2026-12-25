"""A scaffold carrier is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_carrier as live  # noqa: E402
import sprawl_scaffold_carrier as carrier  # noqa: E402


class _Text(str):
    pass


def _row(payload: str = "positions") -> tuple[object, ...]:
    return (
        "scaffold_carrier",
        "node-1",
        payload,
        0,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )


POSITIONS = _row()
SCENE = _row("scene_card")
MESSAGES = _row("room_messages")
OBJECTS = _row("object_channel_events")

_COLUMNS = """
    kind, node_id, payload, carries_pixels, carries_mesh, carries_yaw,
    carries_pitch, carries_movement_mode, carries_pose, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "payload": "positions",
    }
    fields.update(overrides)
    return live.store_scaffold_carrier(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_carrier'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_carrier
            ORDER BY node_id, payload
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
    original = live.check_scaffold_carrier

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_carrier = wrapped
    try:
        with pytest.raises(carrier.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_carrier = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_carrier

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_carrier = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_carrier = original


def test_a_positions_payload_is_the_pull_row() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_carrier"
    assert created["stored"] is False
    assert created["payload"] == "positions"
    assert created["carries_pixels"] is False
    assert created["carries_mesh"] is False
    assert created["carries_yaw"] is False
    assert created["carries_pitch"] is False
    assert created["carries_movement_mode"] is False
    assert created["carries_pose"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [POSITIONS]


def test_each_allowed_payload_is_its_own_row() -> None:
    conn = _private()
    scene = _save(conn, payload="scene_card")
    messages = _save(conn, payload="room_messages")
    objects = _save(conn, payload="object_channel_events")
    assert scene["payload"] == "scene_card"
    assert messages["payload"] == "room_messages"
    assert objects["payload"] == "object_channel_events"
    assert objects["carries_mesh"] is False
    assert _rows(conn) == [OBJECTS, MESSAGES, SCENE]


def test_a_false_stores_flag_stays_off_the_row() -> None:
    conn = _private()
    created = _save(conn, stores=False)
    assert "stores" not in created
    assert _rows(conn) == [POSITIONS]
    assert "stores" not in repr(_rows(conn))


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"payload": "pixels"}, "bad_payload"),
        ({"payload": ""}, "bad_payload"),
        ({"payload": _Text("positions")}, "bad_payload"),
        ({"payload": None}, "bad_payload"),
        ({"carries_pixels": True}, "never_pixels"),
        ({"carries_pixels": 1}, "never_pixels"),
        ({"carries_mesh": True}, "never_a_mesh"),
        ({"carries_yaw": True}, "not_on_the_wire"),
        ({"carries_pitch": True}, "not_on_the_wire"),
        ({"carries_movement_mode": True}, "not_on_the_wire"),
        ({"carries_pose": True}, "not_a_pose"),
        ({"stores": True}, "does_not_store"),
        ({"stores": 1}, "does_not_store"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(carrier.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(carrier.ObservationError) as bad_store:
        live.store_scaffold_carrier(None, node_id="node-1", payload="pixels")
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [POSITIONS]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [POSITIONS]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [POSITIONS]


def test_a_missing_carry_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        for name in (
            "carries_pixels",
            "carries_mesh",
            "carries_yaw",
            "carries_pitch",
            "carries_movement_mode",
            "carries_pose",
        ):
            del result[name]

    created = _with(conn, drop)
    assert "carries_pose" not in created
    assert _rows(conn) == [POSITIONS]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_portal"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_carrier")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_payload_off_the_wire_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["payload"] = "pixels"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_pixels_on_the_wire_are_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["carries_pixels"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("carrier-unstored")

    created = _with(conn, named)
    assert created["stored"] == "carrier-unstored"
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
    assert _rows(conn) == [POSITIONS]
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


def test_a_planted_pixel_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(POSITIONS)
    planted[3] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_carrier ({_COLUMNS})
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


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn, payload="scene_card")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, payload="scene_card")
    assert again["stored"] is False
    assert again["payload"] == "scene_card"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_carrier SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_carrier")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
