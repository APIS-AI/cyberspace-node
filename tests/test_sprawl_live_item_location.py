from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_location as location  # noqa: E402
import sprawl_live_item_location as live  # noqa: E402


ITEM = "item-1"
OWNER = "owner-1"
ACTOR = "actor-2"
ROOM = "room-9"
BOOTH = "booth-3"
COLUMNS = [
    "item_id",
    "owner_subject_id",
    "actor_subject_id",
    "location_type",
    "location_ref",
    "lifecycle",
    "actor_is_owner",
    "has_permission",
    "mode",
    "actor_role",
    "owner_filter",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-item-location-")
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


def _spawn(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "actor_subject_id": OWNER,
        "to_location_type": "room_environment",
        "location_ref": ROOM,
        "actor_is_owner": True,
        "has_permission": False,
        "lifecycle": "active",
    }
    body.update(overrides)
    return live.store_node_spawn(conn, **body)


def _return(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "mode": "return_one",
        "actor_role": "owner",
        "location_ref": OWNER,
        "owner_filter": "",
    }
    body.update(overrides)
    return live.store_node_return(conn, **body)


def _row(conn: sqlite3.Connection, item_id: str = ITEM) -> tuple:
    found = conn.execute(
        """
        SELECT item_id, owner_subject_id, actor_subject_id, location_type,
               location_ref, lifecycle, actor_is_owner, has_permission
        FROM live_item_location
        WHERE item_id = ?
        """,
        (item_id,),
    ).fetchone()
    assert found is not None
    return found


def _return_fields(conn: sqlite3.Connection, item_id: str = ITEM) -> tuple:
    found = conn.execute(
        """
        SELECT mode, actor_role, owner_filter
        FROM live_item_location
        WHERE item_id = ?
        """,
        (item_id,),
    ).fetchone()
    assert found is not None
    return found


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _spawn(conn, **overrides)
    except location.ItemLocationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _refuses_return(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _return(conn, **overrides)
    except location.ItemLocationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_room_spawn_keeps_the_owner_and_writes_once() -> None:
    conn = _private()
    spawned = _spawn(conn)
    assert spawned == {
        "kind": "node_spawn",
        "event": "item.spawned_in_node",
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "actor_subject_id": OWNER,
        "location_type": "room_environment",
        "location_ref": ROOM,
        "lifecycle": "active",
        "actor_is_owner": True,
        "has_permission": False,
        "owner_changed": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _tables(conn) == ["live_item_location"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_item_location)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _row(conn) == (
        ITEM,
        OWNER,
        OWNER,
        "room_environment",
        ROOM,
        "active",
        1,
        0,
    )
    assert _return_fields(conn) == ("", "", "")
    before = _dump(conn)
    changes = conn.total_changes
    again = _spawn(conn)
    assert again == spawned
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_item_location").fetchone()[0] == 1


def test_a_permission_spawn_stores_a_booth() -> None:
    conn = _private()
    spawned = _spawn(
        conn,
        actor_subject_id=ACTOR,
        actor_is_owner=False,
        has_permission=True,
        to_location_type="booth",
        location_ref=BOOTH,
    )
    assert spawned["owner_subject_id"] == OWNER
    assert spawned["actor_subject_id"] == ACTOR
    assert spawned["location_type"] == "booth"
    assert spawned["owner_changed"] is False
    assert spawned["holds_sol"] is False
    assert spawned["writes_balance"] is False
    assert _row(conn) == (
        ITEM,
        OWNER,
        ACTOR,
        "booth",
        BOOTH,
        "active",
        0,
        1,
    )


def test_a_suspended_owner_spawn_keeps_the_owner() -> None:
    conn = _private()
    spawned = _spawn(conn, lifecycle="suspended", actor_is_owner=True)
    assert spawned["owner_subject_id"] == OWNER
    assert spawned["owner_changed"] is False
    assert spawned["lifecycle"] == "suspended"
    assert _row(conn)[1] == OWNER
    assert _row(conn)[5] == "suspended"


def test_a_later_spawn_moves_the_item_and_keeps_the_owner() -> None:
    conn = _private()
    _spawn(conn)
    moved = _spawn(
        conn,
        actor_subject_id=ACTOR,
        actor_is_owner=False,
        has_permission=True,
        to_location_type="booth",
        location_ref=BOOTH,
    )
    assert moved["owner_subject_id"] == OWNER
    assert moved["location_type"] == "booth"
    assert moved["location_ref"] == BOOTH
    assert moved["owner_changed"] is False
    assert _row(conn) == (
        ITEM,
        OWNER,
        ACTOR,
        "booth",
        BOOTH,
        "active",
        0,
        1,
    )
    assert conn.execute("SELECT COUNT(*) FROM live_item_location").fetchone()[0] == 1


def test_a_spawn_that_names_another_owner_writes_nothing() -> None:
    conn = _private()
    _spawn(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "ownership_changed", owner_subject_id="owner-2")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[1] == OWNER


def test_a_refused_spawn_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "id_missing", item_id="")
    _refuses(conn, "id_missing", owner_subject_id="")
    _refuses(conn, "id_missing", actor_subject_id="")
    _refuses(conn, "not_spawn_target", to_location_type="container", location_ref="bag-1")
    _refuses(
        conn,
        "not_spawn_target",
        to_location_type="avatar_inventory",
        location_ref=OWNER,
    )
    _refuses(conn, "ref_missing", location_ref="")
    _refuses(
        conn,
        "spawn_denied",
        actor_subject_id=ACTOR,
        actor_is_owner=False,
        has_permission=False,
    )
    _refuses(conn, "wrapped", lifecycle="wrapped_external")
    _refuses(conn, "quarantined", lifecycle="quarantined", actor_is_owner=True)
    _refuses(
        conn,
        "suspended",
        lifecycle="suspended",
        actor_is_owner=False,
        has_permission=True,
        actor_subject_id=ACTOR,
    )
    assert _tables(conn) == []


def test_a_refused_spawn_leaves_the_stored_row() -> None:
    conn = _private()
    _spawn(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "wrapped", lifecycle="wrapped_external")
    _refuses(
        conn,
        "spawn_denied",
        actor_subject_id=ACTOR,
        actor_is_owner=False,
        has_permission=False,
    )
    _refuses(conn, "not_spawn_target", to_location_type="vault", location_ref="vault-1")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_missing_spawn_does_not_create_the_table() -> None:
    conn = _private()
    _refuses(conn, "id_missing", item_id="")
    assert _tables(conn) == []


def test_store_node_spawn_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_node_spawn(  # type: ignore[misc]
            conn,
            ITEM,
            OWNER,
            OWNER,
            "room_environment",
            ROOM,
            True,
            False,
            "active",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("spawn")
    assert _tables(conn) == []


def test_a_return_puts_the_item_in_avatar_inventory_and_keeps_the_owner() -> None:
    conn = _private()
    _spawn(
        conn,
        actor_subject_id=ACTOR,
        actor_is_owner=False,
        has_permission=True,
        to_location_type="booth",
        location_ref=BOOTH,
    )
    returned = _return(conn)
    assert returned == {
        "kind": "node_return",
        "event": "item.returned_to_owner",
        "item_id": ITEM,
        "owner_subject_id": OWNER,
        "mode": "return_one",
        "actor_role": "owner",
        "location_type": "avatar_inventory",
        "location_ref": OWNER,
        "owner_filter": "",
        "owner_changed": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _row(conn) == (
        ITEM,
        OWNER,
        ACTOR,
        "avatar_inventory",
        OWNER,
        "active",
        0,
        1,
    )
    assert _return_fields(conn) == ("return_one", "owner", "")
    assert conn.execute("SELECT COUNT(*) FROM live_item_location").fetchone()[0] == 1
    before = _dump(conn)
    changes = conn.total_changes
    again = _return(conn)
    assert again == returned
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_later_return_updates_the_mode_and_keeps_the_owner() -> None:
    conn = _private()
    _spawn(conn, lifecycle="suspended")
    _return(conn)
    batched = _return(
        conn,
        mode="return_all_by_owner",
        actor_role="return_permission",
        owner_filter=OWNER,
    )
    assert batched["event"] == "item.return_batch"
    assert batched["mode"] == "return_all_by_owner"
    assert batched["owner_subject_id"] == OWNER
    assert batched["location_type"] == "avatar_inventory"
    assert batched["owner_changed"] is False
    assert batched["holds_sol"] is False
    assert batched["writes_balance"] is False
    assert _row(conn) == (
        ITEM,
        OWNER,
        OWNER,
        "avatar_inventory",
        OWNER,
        "suspended",
        1,
        0,
    )
    assert _return_fields(conn) == ("return_all_by_owner", "return_permission", OWNER)
    assert conn.execute("SELECT COUNT(*) FROM live_item_location").fetchone()[0] == 1


def test_a_later_spawn_after_a_return_clears_the_return_and_keeps_the_owner() -> None:
    conn = _private()
    _spawn(conn)
    _return(conn)
    moved = _spawn(
        conn,
        actor_subject_id=ACTOR,
        actor_is_owner=False,
        has_permission=True,
        to_location_type="booth",
        location_ref=BOOTH,
    )
    assert moved["owner_subject_id"] == OWNER
    assert moved["location_type"] == "booth"
    assert moved["owner_changed"] is False
    assert _row(conn) == (
        ITEM,
        OWNER,
        ACTOR,
        "booth",
        BOOTH,
        "active",
        0,
        1,
    )
    assert _return_fields(conn) == ("", "", "")


def test_a_return_that_names_another_owner_writes_nothing() -> None:
    conn = _private()
    _spawn(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses_return(
        conn,
        "ownership_changed",
        owner_subject_id="owner-2",
        location_ref="owner-2",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[1] == OWNER
    assert _row(conn)[3] == "room_environment"


def test_a_refused_return_writes_nothing() -> None:
    conn = _private()
    _refuses_return(conn, "bad_mode", mode="recall")
    _refuses_return(conn, "return_denied", actor_role="bystander")
    _refuses_return(conn, "bad_target", location_ref=ROOM)
    _refuses_return(conn, "filter_missing", mode="return_all_by_owner", owner_filter="")
    _refuses_return(conn, "id_missing", item_id="")
    assert _tables(conn) == []


def test_a_refused_return_leaves_the_stored_row() -> None:
    conn = _private()
    _spawn(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses_return(conn, "bad_mode", mode="recall")
    _refuses_return(conn, "return_denied", actor_role="bystander")
    _refuses_return(conn, "bad_target", location_ref=ROOM)
    _refuses_return(conn, "filter_missing", mode="return_all_by_owner", owner_filter="")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_missing_return_does_not_create_the_table() -> None:
    conn = _private()
    _refuses_return(conn, "record_missing")
    assert _tables(conn) == []


def test_a_return_for_an_unknown_item_leaves_the_stored_row() -> None:
    conn = _private()
    _spawn(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses_return(conn, "record_missing", item_id="item-2")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[3] == "room_environment"


def test_store_node_return_is_keyword_only() -> None:
    conn = _private()
    _spawn(conn)
    before = _dump(conn)
    try:
        live.store_node_return(  # type: ignore[misc]
            conn,
            ITEM,
            OWNER,
            "return_one",
            "owner",
            OWNER,
        )
    except TypeError:
        pass
    else:
        raise AssertionError("return")
    assert _dump(conn) == before


def test_the_store_does_not_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_item_location.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
