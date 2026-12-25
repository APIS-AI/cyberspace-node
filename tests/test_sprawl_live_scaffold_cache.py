"""A scaffold cache is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_cache as live  # noqa: E402
import sprawl_scaffold_cache as cache  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    viewer_id: str = "viewer-1",
    cached: int = 1,
    dropped: int = 0,
    presented: str = "neural",
) -> tuple[object, ...]:
    return (
        "scaffold_cache",
        "node-1",
        viewer_id,
        "object-1",
        "sha256:abc",
        cached,
        dropped,
        presented,
        0,
        0,
        1,
        1,
    )


NEURAL = _row()
SCAFFOLD = _row(presented="scaffold")
DROPPED = _row(cached=0, dropped=1, presented="scaffold")
MISSING = _row(cached=0, dropped=0, presented="scaffold")
OTHER = _row(viewer_id="viewer-2")

_COLUMNS = """
    kind, node_id, viewer_id, object_id, artifact_pointer,
    cached, dropped, presented, on_node, fetches, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "viewer_id": "viewer-1",
        "object_id": "object-1",
        "artifact_pointer": "sha256:abc",
        "cached": True,
        "dropped": False,
        "presented": "neural",
    }
    fields.update(overrides)
    return live.store_scaffold_cache(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_cache'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_cache
            ORDER BY node_id, viewer_id, object_id, artifact_pointer,
                cached, dropped, presented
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
    original = live.check_scaffold_cache

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_cache = wrapped
    try:
        with pytest.raises(cache.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_cache = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_cache

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_cache = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_cache = original


def test_a_cached_file_may_present_the_paint() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_cache"
    assert created["stored"] is False
    assert created["cached"] is True
    assert created["dropped"] is False
    assert created["presented"] == "neural"
    assert created["artifact_pointer"] == "sha256:abc"
    assert created["on_node"] is False
    assert created["fetches"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [NEURAL]


def test_each_presentation_is_its_own_row() -> None:
    conn = _private()
    neural = _save(conn)
    scaffold = _save(conn, presented="scaffold")
    dropped = _save(
        conn,
        cached=False,
        dropped=True,
        presented="scaffold",
    )
    missing = _save(conn, cached=False, dropped=False, presented="scaffold")
    other = _save(conn, viewer_id="viewer-2")
    assert neural["presented"] == "neural"
    assert scaffold["presented"] == "scaffold"
    assert scaffold["cached"] is True
    assert dropped["dropped"] is True
    assert dropped["artifact_pointer"] == "sha256:abc"
    assert missing["cached"] is False
    assert missing["presented"] == "scaffold"
    assert other["viewer_id"] == "viewer-2"
    assert other["fetches"] is False
    assert _rows(conn) == [MISSING, DROPPED, NEURAL, SCAFFOLD, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"cached": False, "presented": "neural"}, "scaffold_frame"),
        (
            {"cached": False, "dropped": True, "presented": "neural"},
            "scaffold_frame",
        ),
        (
            {"cached": True, "dropped": True, "presented": "scaffold"},
            "bad_cache",
        ),
        ({"on_node": True}, "not_on_the_node"),
        ({"on_node": 1}, "not_on_the_node"),
        ({"fetches": True}, "does_not_fetch"),
        ({"fetches": 1}, "does_not_fetch"),
        ({"presented": "mesh"}, "bad_cache"),
        ({"presented": ""}, "bad_cache"),
        ({"presented": _Text("neural")}, "bad_cache"),
        ({"presented": None}, "bad_cache"),
        ({"cached": 1}, "bad_cache"),
        ({"dropped": 0}, "bad_cache"),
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
        ({"object_id": ""}, "id_missing"),
        ({"object_id": _Text("object-1")}, "id_missing"),
        ({"object_id": None}, "id_missing"),
        ({"artifact_pointer": ""}, "id_missing"),
        ({"artifact_pointer": _Text("sha256:abc")}, "id_missing"),
        ({"artifact_pointer": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(cache.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(cache.ObservationError) as bad_store:
        live.store_scaffold_cache(
            None,
            node_id="node-1",
            viewer_id="viewer-1",
            object_id="object-1",
            artifact_pointer="sha256:abc",
            cached=True,
            dropped=False,
            presented="neural",
            on_node=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [NEURAL]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [NEURAL]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [NEURAL]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [NEURAL]


def test_a_missing_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["on_node"]
        del result["fetches"]

    created = _with(conn, drop)
    assert "on_node" not in created
    assert "fetches" not in created
    assert _rows(conn) == [NEURAL]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_bind"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_cache")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_pointer_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["artifact_pointer"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["artifact_pointer"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["artifact_pointer"] = _Text("sha256:abc")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_cache_that_is_not_a_bool_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["cached"]

    _mutate(conn, missing)

    def numbered(result: dict[str, object]) -> None:
        result["dropped"] = 1

    _mutate(conn, numbered)
    assert _tables(conn) == []


def test_a_planted_drop_that_is_still_cached_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["cached"] = True
        result["dropped"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_planted_neural_without_the_file_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["cached"] = False
        result["dropped"] = False
        result["presented"] = "neural"

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_bad_presentation_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["presented"]

    _mutate(conn, missing)

    def named(result: dict[str, object]) -> None:
        result["presented"] = "mesh"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["presented"] = _Text("neural")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["on_node"] = True

    _mutate(conn, named)

    def fetched(result: dict[str, object]) -> None:
        result["fetches"] = True

    _mutate(conn, fetched)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("cache-unstored")

    created = _with(conn, named)
    assert created["stored"] == "cache-unstored"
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
    assert _rows(conn) == [NEURAL]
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
    assert _rows(conn) == [NEURAL]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_fetch_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(NEURAL)
    planted[9] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_cache ({_COLUMNS})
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
    _save(conn, presented="scaffold")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, presented="scaffold")
    assert again["stored"] is False
    assert again["presented"] == "scaffold"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_cache SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_cache")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
