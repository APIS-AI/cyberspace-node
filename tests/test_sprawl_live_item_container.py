from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_container as container  # noqa: E402
import sprawl_live_item_container as live  # noqa: E402


ITEM = "item-1"
OTHER = "item-2"
BAG = "bag-1"
OTHER_BAG = "bag-2"
CONTENT_OWNER = "owner-content"
CONTAINER_OWNER = "owner-bag"
COLUMNS = [
    "item_id",
    "container_id",
    "content_owner_id",
    "container_owner_id",
    "location_type",
    "location_ref",
    "record_state",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-container-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _place(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "item_id": ITEM,
        "container_id": BAG,
        "content_owner_id": CONTENT_OWNER,
        "container_owner_id": CONTAINER_OWNER,
        "definition_type": "container",
        "held_count": 0,
        "capacity": 2,
        "allowed_types": ["material"],
        "item_definition_type": "material",
        "is_locked": False,
        "ancestor_ids": [],
        "max_nesting_depth": 2,
    }
    body.update(overrides)
    return body


def _put(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.place_content(conn, **_place(**overrides))


def _row(conn: sqlite3.Connection, item_id: str = ITEM) -> tuple:
    found = conn.execute(
        """
        SELECT item_id, container_id, content_owner_id, container_owner_id,
               location_type, location_ref, record_state
        FROM live_item_container
        WHERE item_id = ?
        """,
        (item_id,),
    ).fetchone()
    assert found is not None
    return found


def test_a_place_stores_the_content_owner_and_not_a_balance() -> None:
    conn = _private()
    placed = _put(conn)
    assert placed == {
        "kind": "container_place",
        "event": "item.placed_in_container",
        "item_id": ITEM,
        "container_id": BAG,
        "content_owner_id": CONTENT_OWNER,
        "container_owner_id": CONTAINER_OWNER,
        "location_type": "container",
        "location_ref": BAG,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert placed["content_owner_id"] != placed["container_owner_id"]
    assert _tables(conn) == ["live_item_container"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_item_container)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
    assert _row(conn) == (
        ITEM,
        BAG,
        CONTENT_OWNER,
        CONTAINER_OWNER,
        "container",
        BAG,
        "placed",
    )


def test_a_refused_place_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("not_container", {"definition_type": "material"}),
        ("locked", {"is_locked": True}),
        ("self_nest", {"item_id": BAG, "container_id": BAG}),
        ("over_capacity", {"held_count": 2, "capacity": 2}),
        ("type_refused", {"item_definition_type": "document"}),
        ("id_missing", {"item_id": ""}),
        ("too_deep", {"ancestor_ids": ["outer-1"], "max_nesting_depth": 1}),
    )
    for code, overrides in refused:
        try:
            _put(conn, **overrides)
        except container.ItemContainerError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _put(conn, is_locked=True)
    except container.ItemContainerError as exc:
        assert exc.code == "locked"
    else:
        raise AssertionError("locked")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_item_container").fetchone()[0] == 0


def test_a_second_place_is_status_mismatch_before_the_check() -> None:
    conn = _private()
    _put(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _put(conn, is_locked=True, container_id=OTHER_BAG)
    except container.ItemContainerError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_different_content_owner_is_owner_mismatch() -> None:
    conn = _private()
    _put(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _put(conn, content_owner_id="owner-other", definition_type="material")
    except container.ItemContainerError as exc:
        assert exc.code == "owner_mismatch"
    else:
        raise AssertionError("owner_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_remove_keeps_the_owner() -> None:
    conn = _private()
    _put(conn)
    removed = live.remove_content(
        conn,
        item_id=ITEM,
        container_id=BAG,
        content_owner_id=CONTENT_OWNER,
        owner_changed=False,
    )
    assert removed == {
        "kind": "container_remove",
        "event": "item.removed_from_container",
        "item_id": ITEM,
        "container_id": BAG,
        "content_owner_id": CONTENT_OWNER,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _row(conn) == (
        ITEM,
        BAG,
        CONTENT_OWNER,
        CONTAINER_OWNER,
        "container",
        BAG,
        "removed",
    )
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.remove_content(
            conn,
            item_id=ITEM,
            container_id=BAG,
            content_owner_id=CONTENT_OWNER,
            owner_changed=False,
        )
    except container.ItemContainerError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_remove_with_no_row_does_not_create_the_table() -> None:
    conn = _private()
    try:
        live.remove_content(
            conn,
            item_id=ITEM,
            container_id=BAG,
            content_owner_id=CONTENT_OWNER,
            owner_changed=True,
        )
    except container.ItemContainerError as exc:
        assert exc.code == "container_missing"
    else:
        raise AssertionError("container_missing")
    assert _tables(conn) == []


def test_a_refused_remove_leaves_the_placed_row() -> None:
    conn = _private()
    _put(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.remove_content(
            conn,
            item_id=ITEM,
            container_id=BAG,
            content_owner_id=CONTENT_OWNER,
            owner_changed=True,
        )
    except container.ItemContainerError as exc:
        assert exc.code == "ownership_changed"
    else:
        raise AssertionError("ownership_changed")
    try:
        live.remove_content(
            conn,
            item_id=ITEM,
            container_id=OTHER_BAG,
            content_owner_id=CONTENT_OWNER,
            owner_changed=True,
        )
    except container.ItemContainerError as exc:
        assert exc.code == "container_mismatch"
    else:
        raise AssertionError("container_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[6] == "placed"


def test_a_move_does_not_rewrite_contents() -> None:
    conn = _private()
    _put(conn)
    _put(
        conn,
        item_id=OTHER,
        container_id=OTHER_BAG,
        container_owner_id="owner-other-bag",
    )
    before = _dump(conn)
    changes = conn.total_changes
    moved = live.note_container_moved(
        conn,
        container_id=BAG,
        rewrite_contents=False,
    )
    assert moved == {
        "kind": "container_moved",
        "container_id": BAG,
        "contents_records_unchanged": True,
        "location_type": "container",
        "location_ref": BAG,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _dump(conn) == before
    assert conn.total_changes == changes
    empty = _private()
    noted = live.note_container_moved(
        empty,
        container_id=BAG,
        rewrite_contents=False,
    )
    assert noted["contents_records_unchanged"] is True
    assert _tables(empty) == []


def test_a_rewritten_move_writes_nothing() -> None:
    conn = _private()
    _put(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.note_container_moved(conn, container_id=BAG, rewrite_contents=True)
    except container.ItemContainerError as exc:
        assert exc.code == "contents_rewritten"
    else:
        raise AssertionError("contents_rewritten")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_destroy_keeps_the_contents() -> None:
    conn = _private()
    _put(conn)
    _put(conn, item_id=OTHER)
    live.remove_content(
        conn,
        item_id=OTHER,
        container_id=BAG,
        content_owner_id=CONTENT_OWNER,
        owner_changed=False,
    )
    _put(
        conn,
        item_id="item-3",
        container_id=OTHER_BAG,
        container_owner_id="owner-other-bag",
    )
    released = live.release_container_contents(
        conn,
        container_id=BAG,
        destroy_contents=False,
        next_location="lost",
    )
    assert released == {
        "kind": "container_destroyed",
        "container_id": BAG,
        "contents_exist": True,
        "contents_location": "lost",
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _row(conn) == (
        ITEM,
        BAG,
        CONTENT_OWNER,
        CONTAINER_OWNER,
        "lost",
        "lost",
        "released",
    )
    assert _row(conn, OTHER)[4:] == ("container", BAG, "removed")
    assert _row(conn, "item-3") == (
        "item-3",
        OTHER_BAG,
        CONTENT_OWNER,
        "owner-other-bag",
        "container",
        OTHER_BAG,
        "placed",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_item_container").fetchone()[0] == 3


def test_a_destroy_that_would_delete_contents_writes_nothing() -> None:
    conn = _private()
    _put(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.release_container_contents(
            conn,
            container_id=BAG,
            destroy_contents=True,
            next_location="lost",
        )
    except container.ItemContainerError as exc:
        assert exc.code == "contents_destroyed"
    else:
        raise AssertionError("contents_destroyed")
    try:
        live.release_container_contents(
            conn,
            container_id=BAG,
            destroy_contents=False,
            next_location="inventory",
        )
    except container.ItemContainerError as exc:
        assert exc.code == "bad_location"
    else:
        raise AssertionError("bad_location")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[6] == "placed"


def test_a_second_destroy_is_status_mismatch() -> None:
    conn = _private()
    _put(conn)
    live.release_container_contents(
        conn,
        container_id=BAG,
        destroy_contents=False,
        next_location="unknown",
    )
    assert _row(conn)[4:] == ("unknown", "unknown", "released")
    before = _dump(conn)
    changes = conn.total_changes
    try:
        live.release_container_contents(
            conn,
            container_id=BAG,
            destroy_contents=False,
            next_location="lost",
        )
    except container.ItemContainerError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_removed_item_can_be_placed_again() -> None:
    conn = _private()
    _put(conn)
    live.remove_content(
        conn,
        item_id=ITEM,
        container_id=BAG,
        content_owner_id=CONTENT_OWNER,
        owner_changed=False,
    )
    again = _put(
        conn,
        container_id=OTHER_BAG,
        container_owner_id="owner-other-bag",
        held_count=0,
        capacity=None,
        allowed_types=None,
    )
    assert again["container_id"] == OTHER_BAG
    assert again["content_owner_id"] == CONTENT_OWNER
    assert again["location_ref"] == OTHER_BAG
    assert again["holds_sol"] is False
    assert _row(conn) == (
        ITEM,
        OTHER_BAG,
        CONTENT_OWNER,
        "owner-other-bag",
        "container",
        OTHER_BAG,
        "placed",
    )
