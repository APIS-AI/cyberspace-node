"""A scaffold provenance is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_provenance as live  # noqa: E402
import sprawl_scaffold_provenance as provenance  # noqa: E402


class _Text(str):
    pass


def _row(
    *,
    object_id: str = "object-1",
    pointer: str | None = "sha256:abc",
) -> tuple[object, ...]:
    return (
        "scaffold_provenance",
        "node-1",
        object_id,
        pointer,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )


POINTED = _row()
NONE = _row(pointer=None)
OTHER = _row(object_id="object-2", pointer="sha256:def")

_COLUMNS = """
    kind, node_id, object_id, artifact_pointer, names_mint, opens_wrap,
    bridge_credit, fetches, completes_wrap, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "object_id": "object-1",
        "artifact_pointer": "sha256:abc",
    }
    fields.update(overrides)
    return live.store_scaffold_provenance(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_provenance'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_provenance
            ORDER BY node_id, object_id, artifact_pointer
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
    original = live.check_scaffold_provenance

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_provenance = wrapped
    try:
        with pytest.raises(provenance.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_provenance = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_provenance

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_provenance = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_provenance = original


def test_the_pointer_is_the_provenance() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_provenance"
    assert created["stored"] is False
    assert created["artifact_pointer"] == "sha256:abc"
    assert created["names_mint"] is False
    assert created["opens_wrap"] is False
    assert created["bridge_credit"] is False
    assert created["fetches"] is False
    assert created["completes_wrap"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [POINTED]


def test_a_missing_pointer_is_its_own_row() -> None:
    conn = _private()
    pointed = _save(conn)
    empty = _save(conn, artifact_pointer=None)
    other = _save(conn, object_id="object-2", artifact_pointer="sha256:def")
    assert pointed["artifact_pointer"] == "sha256:abc"
    assert empty["artifact_pointer"] is None
    assert empty["names_mint"] is False
    assert other["object_id"] == "object-2"
    assert other["artifact_pointer"] == "sha256:def"
    assert _rows(conn) == [NONE, POINTED, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"names_mint": True}, "own_spec"),
        ({"names_mint": 1}, "own_spec"),
        ({"opens_wrap": True}, "own_spec"),
        ({"opens_wrap": 1}, "own_spec"),
        ({"bridge_credit": True}, "own_spec"),
        ({"bridge_credit": 1}, "own_spec"),
        ({"fetches": True}, "does_not_fetch"),
        ({"fetches": 1}, "does_not_fetch"),
        ({"completes_wrap": True}, "does_not_wrap"),
        ({"completes_wrap": 1}, "does_not_wrap"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"object_id": ""}, "id_missing"),
        ({"object_id": _Text("object-1")}, "id_missing"),
        ({"object_id": None}, "id_missing"),
        ({"artifact_pointer": ""}, "id_missing"),
        ({"artifact_pointer": _Text("sha256:abc")}, "id_missing"),
        ({"artifact_pointer": 1}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(provenance.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(provenance.ObservationError) as bad_store:
        live.store_scaffold_provenance(
            None,
            node_id="node-1",
            object_id="object-1",
            artifact_pointer="sha256:abc",
            names_mint=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [POINTED]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [POINTED]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [POINTED]


def test_a_missing_claim_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["names_mint"]
        del result["opens_wrap"]
        del result["bridge_credit"]
        del result["fetches"]
        del result["completes_wrap"]

    created = _with(conn, drop)
    assert "names_mint" not in created
    assert "fetches" not in created
    assert _rows(conn) == [POINTED]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_ghost"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_provenance")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_missing_pointer_key_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        del result["artifact_pointer"]

    _mutate(conn, named)

    def empty(result: dict[str, object]) -> None:
        result["artifact_pointer"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["artifact_pointer"] = _Text("sha256:abc")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_mint_on_the_row_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["names_mint"] = True

    _mutate(conn, named)

    def opened(result: dict[str, object]) -> None:
        result["opens_wrap"] = True

    _mutate(conn, opened)

    def credited(result: dict[str, object]) -> None:
        result["bridge_credit"] = True

    _mutate(conn, credited)
    assert _tables(conn) == []


def test_a_fetch_on_the_row_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["fetches"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_completed_wrap_on_the_row_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["completes_wrap"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("provenance-unstored")

    created = _with(conn, named)
    assert created["stored"] == "provenance-unstored"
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
    assert _rows(conn) == [POINTED]
    assert "closed" not in repr(_rows(conn))


def test_a_true_closed_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["closed"] = True

    _mutate(conn, named)
    assert _tables(conn) == []


def test_a_planted_fetch_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(POINTED)
    planted[7] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_provenance ({_COLUMNS})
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


def test_the_same_pointer_does_not_write_again() -> None:
    conn = _private()
    _save(conn, artifact_pointer=None)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn, artifact_pointer=None)
    assert again["stored"] is False
    assert again["artifact_pointer"] is None
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_provenance SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_provenance")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
