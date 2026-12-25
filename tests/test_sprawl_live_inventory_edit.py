"""An inventory edit is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_inventory_edit as edited  # noqa: E402
import sprawl_live_inventory_edit as live  # noqa: E402


class _Text(str):
    pass


SAME = (
    "inventory_edit",
    "plugin-document",
    "entry-1",
    "entry-2",
    "hash-blank",
    "hash-blank",
    "hash-blank",
    1,
    0,
    0,
    1,
    1,
)

MOVED = (
    "inventory_edit",
    "plugin-document",
    "entry-1",
    "entry-2",
    "hash-blank",
    "hash-edited",
    "hash-blank",
    1,
    1,
    1,
    1,
    1,
)

_COLUMNS = """
    kind, plugin_id, entry_id, other_entry_id, prior_hash, next_hash,
    other_hash, plugin_on, pointer_moved, new_body, accepted, readable
"""


def _private() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _save(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    fields: dict[str, object] = {
        "plugin_id": "plugin-document",
        "entry_id": "entry-1",
        "other_entry_id": "entry-2",
        "prior_hash": "hash-blank",
        "next_hash": "hash-blank",
        "other_hash": "hash-blank",
        "pointer_moved": False,
        "new_body": False,
        "plugin_on": True,
    }
    fields.update(overrides)
    return live.store_inventory_edit(conn, **fields)


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    found = conn.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type = 'table' AND name = 'live_inventory_edit'
        """
    ).fetchone()
    if found is None:
        return []
    return [
        tuple(row)
        for row in conn.execute(
            f"""
            SELECT {_COLUMNS}
            FROM live_inventory_edit
            ORDER BY plugin_id, entry_id, other_entry_id, prior_hash,
                next_hash, other_hash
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


def _mutate(conn: sqlite3.Connection, edit, **overrides: object) -> None:
    original = live.check_inventory_edit

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_edit = wrapped
    try:
        with pytest.raises(edited.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == "history_rewrite"
    finally:
        live.check_inventory_edit = original


def _with(
    conn: sqlite3.Connection,
    edit,
    **overrides: object,
) -> dict[str, object]:
    original = live.check_inventory_edit

    def wrapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        edit(result)
        return result

    live.check_inventory_edit = wrapped
    try:
        return _save(conn, **overrides)
    finally:
        live.check_inventory_edit = original


def test_the_same_hash_leaves_the_pointer() -> None:
    conn = _private()
    created = _save(conn)
    assert created["kind"] == "inventory_edit"
    assert created["plugin_id"] == "plugin-document"
    assert created["entry_id"] == "entry-1"
    assert created["other_entry_id"] == "entry-2"
    assert created["prior_hash"] == "hash-blank"
    assert created["next_hash"] == "hash-blank"
    assert created["other_hash"] == "hash-blank"
    assert created["plugin_on"] is True
    assert created["pointer_moved"] is False
    assert created["new_body"] is False
    assert created["joins"] is False
    assert created["stored"] is False
    assert _rows(conn) == [SAME]
    names = [
        str(row[1])
        for row in conn.execute("PRAGMA table_info(live_inventory_edit)")
    ]
    assert names == [
        "kind",
        "plugin_id",
        "entry_id",
        "other_entry_id",
        "prior_hash",
        "next_hash",
        "other_hash",
        "plugin_on",
        "pointer_moved",
        "new_body",
        "accepted",
        "readable",
    ]
    assert "joins" not in names
    assert "holds_sol" not in names
    assert "balance" not in names
    assert "fee" not in names
    assert _tables(conn) == ["live_inventory_edit"]


def test_a_different_claim_is_another_row() -> None:
    conn = _private()
    _save(conn)
    moved = _save(
        conn,
        next_hash="hash-edited",
        pointer_moved=True,
        new_body=True,
    )
    assert moved["next_hash"] == "hash-edited"
    assert moved["pointer_moved"] is True
    assert moved["new_body"] is True
    assert moved["other_hash"] == "hash-blank"
    assert moved["stored"] is False
    spaced = _save(conn, entry_id=" ", other_entry_id="entry-9")
    assert spaced["entry_id"] == " "
    prior = _save(
        conn,
        prior_hash=" ",
        other_hash=" ",
        next_hash="hash-blank",
        pointer_moved=True,
        new_body=True,
    )
    assert prior["prior_hash"] == " "
    assert prior["other_hash"] == " "
    other = _save(conn, other_entry_id="entry-3")
    assert other["other_entry_id"] == "entry-3"
    plugin = _save(conn, plugin_id="plugin-other")
    assert plugin["plugin_id"] == "plugin-other"
    kept = _save(
        conn,
        prior_hash="hash-other",
        other_hash="hash-other",
        next_hash="hash-blank",
        pointer_moved=True,
        new_body=True,
    )
    assert kept["prior_hash"] == "hash-other"
    assert kept["other_hash"] == "hash-other"
    assert _rows(conn) == [
        (
            "inventory_edit",
            "plugin-document",
            " ",
            "entry-9",
            "hash-blank",
            "hash-blank",
            "hash-blank",
            1,
            0,
            0,
            1,
            1,
        ),
        (
            "inventory_edit",
            "plugin-document",
            "entry-1",
            "entry-2",
            " ",
            "hash-blank",
            " ",
            1,
            1,
            1,
            1,
            1,
        ),
        SAME,
        MOVED,
        (
            "inventory_edit",
            "plugin-document",
            "entry-1",
            "entry-2",
            "hash-other",
            "hash-blank",
            "hash-other",
            1,
            1,
            1,
            1,
            1,
        ),
        (
            "inventory_edit",
            "plugin-document",
            "entry-1",
            "entry-3",
            "hash-blank",
            "hash-blank",
            "hash-blank",
            1,
            0,
            0,
            1,
            1,
        ),
        (
            "inventory_edit",
            "plugin-other",
            "entry-1",
            "entry-2",
            "hash-blank",
            "hash-blank",
            "hash-blank",
            1,
            0,
            0,
            1,
            1,
        ),
    ]


def test_refusals_do_not_write() -> None:
    conn = _private()
    refusals = (
        ({"plugin_on": False}, "plugin_off"),
        ({"plugin_on": "edit-secret"}, "plugin_off"),
        ({"other_entry_id": "entry-1"}, "other_copy"),
        ({"other_hash": "hash-other"}, "others_keep_the_hash"),
        ({"pointer_moved": True}, "pointer_stays"),
        ({"new_body": True}, "no_new_body"),
        (
            {
                "next_hash": "hash-edited",
                "pointer_moved": False,
                "new_body": True,
            },
            "entry_moves",
        ),
        (
            {
                "next_hash": "hash-edited",
                "pointer_moved": True,
                "new_body": False,
            },
            "new_body",
        ),
        ({"plugin_id": ""}, "id_missing"),
        ({"entry_id": None}, "id_missing"),
        ({"prior_hash": ""}, "id_missing"),
        ({"pointer_moved": 1}, "pointer_stays"),
        ({"new_body": "body"}, "new_body"),
        ({"joins": True}, "does_not_join"),
        ({"joins": 1}, "does_not_join"),
        ({"holds_sol": True}, "holds_sol"),
        ({"writes_balance": True}, "writes_balance"),
        ({"routes_sol": True}, "routes_sol"),
    )
    for overrides, code in refusals:
        with pytest.raises(edited.ObservationError) as caught:
            _save(conn, **overrides)
        assert caught.value.code == code
    assert _tables(conn) == []
    assert "edit-secret" not in repr(_rows(conn))


def test_a_bad_connection_is_refused() -> None:
    with pytest.raises(edited.ObservationError) as caught:
        live.store_inventory_edit(
            None,
            plugin_id="plugin-document",
            entry_id="entry-1",
            other_entry_id="entry-2",
            prior_hash="hash-blank",
            next_hash="hash-blank",
            other_hash="hash-blank",
            pointer_moved=False,
            new_body=False,
            plugin_on=True,
        )
    assert caught.value.code == "bad_store"


def test_a_missing_kind_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["kind"]

    _with(conn, drop)
    assert _rows(conn) == [SAME]


def test_a_missing_accepted_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        result.pop("accepted", None)

    _with(conn, drop)
    assert _rows(conn) == [SAME]


def test_a_missing_readable_bit_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["readable"]

    _with(conn, drop)
    assert _rows(conn) == [SAME]


def test_a_missing_plugin_on_still_records_as_true() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["plugin_on"]

    created = _with(conn, drop)
    assert "plugin_on" not in created
    assert _rows(conn) == [SAME]


def test_a_missing_pointer_moved_still_records_as_that_bit() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["pointer_moved"]

    created = _with(conn, drop)
    assert "pointer_moved" not in created
    moved = _with(
        conn,
        drop,
        next_hash="hash-edited",
        pointer_moved=True,
        new_body=True,
    )
    assert "pointer_moved" not in moved
    assert _rows(conn) == [SAME, MOVED]


def test_a_missing_new_body_still_records_as_that_bit() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["new_body"]

    created = _with(conn, drop)
    assert "new_body" not in created
    moved = _with(
        conn,
        drop,
        next_hash="hash-edited",
        pointer_moved=True,
        new_body=True,
    )
    assert "new_body" not in moved
    assert _rows(conn) == [SAME, MOVED]


def test_a_missing_joins_still_records_the_row() -> None:
    conn = _private()

    def drop(result: dict[str, object]) -> None:
        del result["joins"]

    created = _with(conn, drop)
    assert "joins" not in created
    assert _rows(conn) == [SAME]
    assert "joins" not in repr(_rows(conn))


def test_a_missing_entry_is_history_rewrite() -> None:
    conn = _private()

    def entry(result: dict[str, object]) -> None:
        del result["entry_id"]

    _mutate(conn, entry)

    def other(result: dict[str, object]) -> None:
        del result["other_entry_id"]

    _mutate(conn, other)

    def prior(result: dict[str, object]) -> None:
        del result["prior_hash"]

    _mutate(conn, prior)

    def nxt(result: dict[str, object]) -> None:
        del result["next_hash"]

    _mutate(conn, nxt)

    def kept(result: dict[str, object]) -> None:
        del result["other_hash"]

    _mutate(conn, kept)
    assert _tables(conn) == []


def test_a_bad_key_on_the_return_is_history_rewrite() -> None:
    conn = _private()

    def empty(result: dict[str, object]) -> None:
        result["entry_id"] = ""

    _mutate(conn, empty)

    def subclass(result: dict[str, object]) -> None:
        result["prior_hash"] = _Text("hash-blank")

    _mutate(conn, subclass)

    def kept(result: dict[str, object]) -> None:
        result["other_hash"] = "hash-other"

    _mutate(conn, kept)
    assert _tables(conn) == []
    assert "hash-other" not in repr(_rows(conn))


def test_a_pointer_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["pointer_moved"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["pointer_moved"] = 0

    _mutate(conn, counted)

    def stayed(result: dict[str, object]) -> None:
        result["pointer_moved"] = False

    _mutate(
        conn,
        stayed,
        next_hash="hash-edited",
        pointer_moved=True,
        new_body=True,
    )
    assert _tables(conn) == []


def test_a_new_body_that_does_not_match_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["new_body"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["new_body"] = "edit-secret"

    _mutate(conn, counted)

    def stayed(result: dict[str, object]) -> None:
        result["new_body"] = False

    _mutate(
        conn,
        stayed,
        next_hash="hash-edited",
        pointer_moved=True,
        new_body=True,
    )
    assert _tables(conn) == []
    assert "edit-secret" not in repr(_rows(conn))


def test_a_false_plugin_on_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["plugin_on"] = False

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["plugin_on"] = 1

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_wrong_kind_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["kind"] = "inventory_read"

    _mutate(conn, named)

    def subclass(result: dict[str, object]) -> None:
        result["kind"] = _Text("inventory_edit")

    _mutate(conn, subclass)
    assert _tables(conn) == []


def test_a_joins_that_is_not_false_is_history_rewrite() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["joins"] = True

    _mutate(conn, named)

    def counted(result: dict[str, object]) -> None:
        result["holds_sol"] = 0

    _mutate(conn, counted)
    assert _tables(conn) == []


def test_a_stored_bit_that_is_not_a_bool_returns_without_a_write() -> None:
    conn = _private()

    def named(result: dict[str, object]) -> None:
        result["stored"] = 0

    created = _with(conn, named)
    assert created["stored"] == 0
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
    assert _rows(conn) == [SAME]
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
    assert _rows(conn) == [SAME]
    assert "stores" not in repr(_rows(conn))


def _plant(conn: sqlite3.Connection, planted: list[object]) -> str:
    live.ensure_schema(conn)
    conn.execute(
        f"""
        INSERT INTO live_inventory_edit ({_COLUMNS})
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        tuple(planted),
    )
    return "\n".join(conn.iterdump())


def test_a_different_bit_for_the_same_six_is_history_rewrite() -> None:
    for index, planted_bit in ((7, 0), (8, 1), (9, 1)):
        conn = _private()
        planted = list(SAME)
        planted[index] = planted_bit
        before = _plant(conn, planted)
        _mutate(conn, lambda result: None)
        assert "\n".join(conn.iterdump()) == before
        assert _rows(conn) == [tuple(planted)]


def test_the_same_six_do_not_write_again() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    changes = conn.total_changes
    again = _save(conn)
    assert again["stored"] is False
    assert again["pointer_moved"] is False
    assert "\n".join(conn.iterdump()) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [SAME]


def test_the_table_is_append_only() -> None:
    conn = _private()
    _save(conn)
    before = "\n".join(conn.iterdump())
    try:
        conn.execute("UPDATE live_inventory_edit SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_inventory_edit")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert "\n".join(conn.iterdump()) == before
