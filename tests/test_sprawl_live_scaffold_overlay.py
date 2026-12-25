"""A scaffold overlay is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_overlay as live  # noqa: E402
import sprawl_scaffold_overlay as overlay  # noqa: E402


class _Text(str):
    pass


def _row(name: str = "chat", viewer_id: str = "viewer-1") -> tuple[object, ...]:
    return (
        "scaffold_overlay",
        "node-1",
        viewer_id,
        name,
        "shown",
        0,
        0,
        0,
        1,
        1,
    )


CHAT = _row()
NAMETAG = _row("nametag")
RETICLE = _row("reticle")
TELEMETRY = _row("telemetry")
AUDIO = _row("audio")
OTHER = _row(viewer_id="viewer-2")

_COLUMNS = """
    kind, node_id, viewer_id, overlay, locked_to, baked, in_diffusion, draws,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "overlay": "chat",
        "locked_to": "shown",
    }
    fields.update(overrides)
    return live.store_scaffold_overlay(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_overlay'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_overlay
            ORDER BY node_id, viewer_id, overlay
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
    original = live.check_scaffold_overlay

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_overlay = wrapped
    try:
        with pytest.raises(overlay.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_overlay = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_overlay

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_overlay = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_overlay = original


def test_a_chat_overlay_follows_the_shown_frame() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_overlay"
    assert created["stored"] is False
    assert created["overlay"] == "chat"
    assert created["locked_to"] == "shown"
    assert created["baked"] is False
    assert created["in_diffusion"] is False
    assert created["draws"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [CHAT]


def test_each_overlay_is_its_own_row() -> None:
    conn = _private()
    chat = _save(conn)
    nametag = _save(conn, overlay="nametag")
    reticle = _save(conn, overlay="reticle")
    telemetry = _save(conn, overlay="telemetry")
    audio = _save(conn, overlay="audio")
    other = _save(conn, viewer_id="viewer-2")
    assert chat["overlay"] == "chat"
    assert nametag["overlay"] == "nametag"
    assert reticle["overlay"] == "reticle"
    assert telemetry["overlay"] == "telemetry"
    assert audio["overlay"] == "audio"
    assert other["viewer_id"] == "viewer-2"
    assert other["locked_to"] == "shown"
    assert _rows(conn) == [AUDIO, CHAT, NAMETAG, RETICLE, TELEMETRY, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"overlay": "model"}, "bad_overlay"),
        ({"overlay": ""}, "bad_overlay"),
        ({"overlay": _Text("chat")}, "bad_overlay"),
        ({"overlay": None}, "bad_overlay"),
        ({"locked_to": "model"}, "locked_to_shown"),
        ({"locked_to": ""}, "locked_to_shown"),
        ({"locked_to": _Text("shown")}, "locked_to_shown"),
        ({"locked_to": None}, "locked_to_shown"),
        ({"baked": True}, "outside_the_model"),
        ({"baked": 1}, "outside_the_model"),
        ({"in_diffusion": True}, "outside_the_model"),
        ({"in_diffusion": 1}, "outside_the_model"),
        ({"draws": True}, "does_not_draw"),
        ({"draws": 1}, "does_not_draw"),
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
        with pytest.raises(overlay.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(overlay.ObservationError) as bad_store:
        live.store_scaffold_overlay(
            None,
            node_id="node-1",
            viewer_id="viewer-1",
            overlay="model",
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [CHAT]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [CHAT]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [CHAT]


def test_a_missing_lock_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["locked_to"]
        del result["baked"]
        del result["in_diffusion"]
        del result["draws"]

    created = _with(conn, drop)
    assert "locked_to" not in created
    assert "baked" not in created
    assert _rows(conn) == [CHAT]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_agent"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_overlay")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_an_overlay_off_the_frame_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["overlay"] = "model"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_lock_off_the_shown_frame_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["locked_to"] = "model"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["locked_to"] = _Text("shown")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_baked_overlay_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["baked"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_diffusion_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["in_diffusion"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_draw_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["draws"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("overlay-unstored")

    created = _with(conn, named)
    assert created["stored"] == "overlay-unstored"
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
    assert _rows(conn) == [CHAT]
    assert "closed" not in repr(_rows(conn))


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_true_bakes_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["bakes"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_false_bakes_flag_stays_off_the_row() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["bakes"] = False

    created = _with(conn, named)
    assert created["bakes"] is False
    assert _rows(conn) == [CHAT]
    assert "bakes" not in repr(_rows(conn))


def test_a_planted_bake_bit_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(CHAT)
    planted[5] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_overlay ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
    _save(conn, overlay="nametag")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, overlay="nametag")
    assert again["stored"] is False
    assert again["overlay"] == "nametag"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_overlay SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_overlay")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
