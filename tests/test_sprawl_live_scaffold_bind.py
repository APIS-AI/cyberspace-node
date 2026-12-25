"""A scaffold bind is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_bind as live  # noqa: E402
import sprawl_scaffold_bind as bind  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    object_id: str = "lamp-1",
    other_object_id: str = "table-1",
    bound_object_id: str = "lamp-1",
    artifact_pointer: str = "sha256:abc",
) -> tuple[object, ...]:
    return (
        "scaffold_bind",
        "node-1",
        object_id,
        other_object_id,
        bound_object_id,
        artifact_pointer,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )


PLAIN = _row()
POINTED = _row(artifact_pointer="sha256:def")
OTHER = _row(
    object_id="lamp-2",
    other_object_id="chair-1",
    bound_object_id="lamp-2",
)

_COLUMNS = """
    kind, node_id, object_id, other_object_id, bound_object_id,
    artifact_pointer, bleeds, emote_kv, loads_on_node, fetches, stalls,
    accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "object_id": "lamp-1",
        "other_object_id": "table-1",
        "artifact_pointer": "sha256:abc",
        "bound_object_id": "lamp-1",
    }
    fields.update(overrides)
    return live.store_scaffold_bind(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_bind'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_bind
            ORDER BY node_id, object_id, other_object_id,
                bound_object_id, artifact_pointer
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
    original = live.check_scaffold_bind

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_bind = wrapped
    try:
        with pytest.raises(bind.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_bind = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_bind

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_bind = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_bind = original


def test_a_pointer_stays_on_its_object() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_bind"
    assert created["stored"] is False
    assert created["object_id"] == "lamp-1"
    assert created["other_object_id"] == "table-1"
    assert created["bound_object_id"] == "lamp-1"
    assert created["artifact_pointer"] == "sha256:abc"
    assert created["bleeds"] is False
    assert created["fetches"] is False
    assert created["stalls"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [PLAIN]


def test_another_pointer_is_its_own_row() -> None:
    conn = _private()
    first = _save(conn)
    pointed = _save(conn, artifact_pointer="sha256:def")
    other = _save(
        conn,
        object_id="lamp-2",
        other_object_id="chair-1",
        bound_object_id="lamp-2",
    )
    assert first["artifact_pointer"] == "sha256:abc"
    assert pointed["artifact_pointer"] == "sha256:def"
    assert pointed["bleeds"] is False
    assert other["object_id"] == "lamp-2"
    assert other["bound_object_id"] == "lamp-2"
    assert other["stalls"] is False
    assert _rows(conn) == [PLAIN, POINTED, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"other_object_id": "lamp-1"}, "same_object"),
        ({"bound_object_id": "table-1"}, "other_object"),
        ({"bleeds": True}, "no_bleed"),
        ({"bleeds": 1}, "no_bleed"),
        ({"emote_kv": True}, "no_emote_kv"),
        ({"emote_kv": 1}, "no_emote_kv"),
        ({"checkpoint": "fps-castle"}, "one_backbone"),
        ({"loads_on_node": True}, "not_on_the_node"),
        ({"loads_on_node": 1}, "not_on_the_node"),
        ({"size": 5_000_000}, "unmeasured"),
        ({"swap_ms": 2}, "unmeasured"),
        ({"size": 0, "swap_ms": 0}, "unmeasured"),
        ({"fetches": True}, "does_not_fetch"),
        ({"fetches": 1}, "does_not_fetch"),
        ({"stalls": True}, "does_not_stall"),
        ({"stalls": 1}, "does_not_stall"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"object_id": ""}, "id_missing"),
        ({"object_id": _Text("lamp-1")}, "id_missing"),
        ({"object_id": None}, "id_missing"),
        ({"other_object_id": ""}, "id_missing"),
        ({"other_object_id": _Text("table-1")}, "id_missing"),
        ({"other_object_id": None}, "id_missing"),
        ({"artifact_pointer": ""}, "id_missing"),
        ({"artifact_pointer": _Text("sha256:abc")}, "id_missing"),
        ({"artifact_pointer": None}, "id_missing"),
        ({"bound_object_id": ""}, "id_missing"),
        ({"bound_object_id": _Text("lamp-1")}, "id_missing"),
        ({"bound_object_id": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(bind.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(bind.ObservationError) as bad_store:
        live.store_scaffold_bind(
            None,
            node_id="node-1",
            object_id="lamp-1",
            other_object_id="table-1",
            artifact_pointer="sha256:abc",
            bound_object_id="lamp-1",
            bleeds=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [PLAIN]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [PLAIN]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [PLAIN]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [PLAIN]


def test_a_missing_flag_still_records_as_false() -> None:
    for field in ("bleeds", "emote_kv", "loads_on_node", "fetches", "stalls"):
        conn = _private()

        def drop(result: dict[str, object], name: str = field) -> None:
            del result[name]

        created = _with(conn, drop)
        assert field not in created
        assert _rows(conn) == [PLAIN]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_aperture"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_bind")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_planted_same_object_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["other_object_id"] = result["object_id"]

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_different_bound_id_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["bound_object_id"] = "table-1"

    _mutate(conn, named)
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

    def cleared(result: dict[str, object]) -> None:
        result["artifact_pointer"] = None

    _mutate(conn, cleared)
    assert _tables(conn) == []


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()
    for field in ("bleeds", "emote_kv", "loads_on_node", "fetches", "stalls"):

        def named(result: dict[str, object], name: str = field) -> None:
            result[name] = True

        _mutate(conn, named)
    assert _tables(conn) == []


def test_a_checkpoint_on_the_card_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["checkpoint"] = "fps-castle"

    _mutate(conn, named)

    def sized(result: dict[str, object]) -> None:
        result["size"] = 5_000_000

    _mutate(conn, sized)

    def timed(result: dict[str, object]) -> None:
        result["swap_ms"] = 2

    _mutate(conn, timed)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("bind-unstored")

    created = _with(conn, named)
    assert created["stored"] == "bind-unstored"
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
    assert _rows(conn) == [PLAIN]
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
    assert _rows(conn) == [PLAIN]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_bleed_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(PLAIN)
    planted[6] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_bind ({_COLUMNS})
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


def test_the_same_reading_does_not_write_again() -> None:
    conn = _private()
    _save(conn, artifact_pointer="sha256:def")
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, artifact_pointer="sha256:def")
    assert again["stored"] is False
    assert again["artifact_pointer"] == "sha256:def"
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_bind SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_bind")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
