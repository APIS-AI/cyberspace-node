"""A scaffold label is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scaffold_label as live  # noqa: E402
import sprawl_scaffold_label as label  # noqa: E402


class _Text(str):
    pass


class _Count(int):
    pass


def _row(
    *,
    scaffold_id: str = "scaffold-1",
    checkpoint: str | None = None,
    latent_width: int | None = None,
    latent_height: int | None = None,
    other_scaffold_id: str | None = None,
) -> tuple[object, ...]:
    return (
        "scaffold_label",
        "node-1",
        scaffold_id,
        checkpoint,
        latent_width,
        latent_height,
        other_scaffold_id,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )


BARE = _row()
NAMED = _row(checkpoint="wan")
SIZED = _row(
    checkpoint="wan",
    latent_width=30,
    latent_height=54,
)
SAME = _row(
    checkpoint="wan",
    latent_width=30,
    latent_height=54,
    other_scaffold_id="scaffold-1",
)
OTHER = _row(scaffold_id="scaffold-2")

_COLUMNS = """
    kind, node_id, scaffold_id, checkpoint, latent_width, latent_height,
    other_scaffold_id, contract_name, contract_latent, changes_scaffold,
    measured, runs, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "node_id": "node-1",
        "scaffold_id": "scaffold-1",
    }
    fields.update(overrides)
    return live.store_scaffold_label(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_scaffold_label'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_scaffold_label
            ORDER BY node_id, scaffold_id, checkpoint, latent_width,
                latent_height, other_scaffold_id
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
    original = live.check_scaffold_label

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_label = wrapped
    try:
        with pytest.raises(label.ObservationError) as caught:
            _save(conn)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_scaffold_label = original


def _with(conn: sqlite3.Connection, edit) -> dict[str, object]:
    original = live.check_scaffold_label

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_scaffold_label = wrapped
    try:
        return _save(conn)
    finally:
        live.check_scaffold_label = original


def test_the_scaffold_stands_with_no_checkpoint() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "scaffold_label"
    assert created["stored"] is False
    assert created["checkpoint"] is None
    assert created["latent_width"] is None
    assert created["latent_height"] is None
    assert created["other_scaffold_id"] is None
    assert created["contract_name"] is False
    assert created["measured"] is False
    assert created["runs"] is False
    assert created["joins"] is False
    again = _save(conn)
    assert again["stored"] is False
    assert _rows(conn) == [BARE]


def test_a_named_checkpoint_is_another_row() -> None:
    conn = _private()
    bare = _save(conn)
    named = _save(conn, checkpoint="wan")
    sized = _save(
        conn,
        checkpoint="wan",
        latent_width=30,
        latent_height=54,
    )
    same = _save(
        conn,
        checkpoint="wan",
        latent_width=30,
        latent_height=54,
        other_scaffold_id="scaffold-1",
    )
    other = _save(conn, scaffold_id="scaffold-2")
    assert bare["checkpoint"] is None
    assert named["checkpoint"] == "wan"
    assert named["latent_width"] is None
    assert named["contract_name"] is False
    assert sized["latent_width"] == 30
    assert sized["latent_height"] == 54
    assert sized["other_scaffold_id"] is None
    assert sized["contract_latent"] is False
    assert same["other_scaffold_id"] == "scaffold-1"
    assert same["scaffold_id"] == "scaffold-1"
    assert same["changes_scaffold"] is False
    assert other["scaffold_id"] == "scaffold-2"
    assert other["runs"] is False
    assert _rows(conn) == [BARE, NAMED, SIZED, SAME, OTHER]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"checkpoint": "wan", "other_scaffold_id": "scaffold-2"}, "leaves_the_scaffold"),
        ({"other_scaffold_id": ""}, "id_missing"),
        ({"other_scaffold_id": _Text("scaffold-1")}, "id_missing"),
        ({"contract_name": True}, "not_the_contract"),
        ({"contract_name": 1}, "not_the_contract"),
        ({"contract_latent": True}, "not_the_contract"),
        ({"contract_latent": 1}, "not_the_contract"),
        ({"changes_scaffold": True}, "leaves_the_scaffold"),
        ({"changes_scaffold": 1}, "leaves_the_scaffold"),
        ({"measured": True}, "unmeasured"),
        ({"measured": 1}, "unmeasured"),
        ({"runs": True}, "does_not_run"),
        ({"runs": 1}, "does_not_run"),
        ({"latent_width": 30}, "bad_latent"),
        ({"latent_height": 54}, "bad_latent"),
        ({"latent_width": 0, "latent_height": 54}, "bad_latent"),
        ({"latent_width": -1, "latent_height": 54}, "bad_latent"),
        ({"latent_width": True, "latent_height": 54}, "bad_latent"),
        ({"latent_width": _Count(30), "latent_height": 54}, "bad_latent"),
        ({"checkpoint": ""}, "bad_label"),
        ({"checkpoint": _Text("wan")}, "bad_label"),
        ({"checkpoint": 1}, "bad_label"),
        ({"joins": True}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
        ({"node_id": ""}, "id_missing"),
        ({"node_id": _Text("node-1")}, "id_missing"),
        ({"node_id": None}, "id_missing"),
        ({"scaffold_id": ""}, "id_missing"),
        ({"scaffold_id": _Text("scaffold-1")}, "id_missing"),
        ({"scaffold_id": None}, "id_missing"),
    )
    for overrides, code in refusals:
        with pytest.raises(label.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    with pytest.raises(label.ObservationError) as bad_store:
        live.store_scaffold_label(
            None,
            node_id="node-1",
            scaffold_id="label-secret",
            runs=True,
        )
    assert bad_store.value.code == "bad_store"
    assert _tables(conn) == []


def test_a_non_bool_join_still_records_the_row() -> None:
    conn = _private()
    created = _save(conn, joins=1)
    assert created["joins"] is False
    assert _rows(conn) == [BARE]


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    created = _with(conn, drop)
    assert "kind" not in created
    assert _rows(conn) == [BARE]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    created = _with(conn, drop)
    assert "accepted" not in created
    assert _rows(conn) == [BARE]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    created = _with(conn, drop)
    assert "readable" not in created
    assert _rows(conn) == [BARE]


def test_a_missing_flag_still_records_as_false() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["contract_name"]
        del result["contract_latent"]
        del result["changes_scaffold"]
        del result["measured"]
        del result["runs"]

    created = _with(conn, drop)
    assert "contract_name" not in created
    assert "runs" not in created
    assert _rows(conn) == [BARE]


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "scaffold_conditioning"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("scaffold_label")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_id_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["scaffold_id"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["scaffold_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["scaffold_id"] = _Text("scaffold-1")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_bad_checkpoint_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["checkpoint"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["checkpoint"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["checkpoint"] = _Text("wan")

    _mutate(conn, subclass)

    def numbered(result: dict[str, object]) -> None:
        result["checkpoint"] = 1

    _mutate(conn, numbered)
    assert _tables(conn) == []


def test_a_bad_latent_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["latent_width"]

    _mutate(conn, missing)

    def one_side(result: dict[str, object]) -> None:
        result["latent_width"] = 30
        result["latent_height"] = None

    _mutate(conn, one_side)

    def numbered(result: dict[str, object]) -> None:
        result["latent_width"] = True
        result["latent_height"] = 54

    _mutate(conn, numbered)

    def empty(result: dict[str, object]) -> None:
        result["latent_width"] = 0
        result["latent_height"] = 54

    _mutate(conn, empty)
    assert _tables(conn) == []


def test_a_bad_other_scaffold_is_history_rewrite() -> None:
    conn = _private()

    def missing(result: dict[str, object]) -> None:
        del result["other_scaffold_id"]

    _mutate(conn, missing)

    def empty(result: dict[str, object]) -> None:
        result["other_scaffold_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["other_scaffold_id"] = _Text("scaffold-1")

    _mutate(conn, subclass)

    def other(result: dict[str, object]) -> None:
        result["other_scaffold_id"] = "scaffold-2"

    _mutate(conn, other)
    assert _tables(conn) == []


def test_a_true_flag_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["contract_name"] = True

    _mutate(conn, named)

    def running(result: dict[str, object]) -> None:
        result["runs"] = True

    _mutate(conn, running)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = _Text("label-unstored")

    created = _with(conn, named)
    assert created["stored"] == "label-unstored"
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
    assert _rows(conn) == [BARE]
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
    assert _rows(conn) == [BARE]
    assert "stores" not in repr(_rows(conn))


def test_a_planted_run_that_differs_is_history_rewrite() -> None:
    conn = _private()
    planted = list(BARE)
    planted[11] = 1
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_scaffold_label ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def test_the_same_null_checkpoint_does_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["checkpoint"] is None
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_scaffold_label SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_scaffold_label")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
