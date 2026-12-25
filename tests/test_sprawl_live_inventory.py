from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_item_definition as item_definition
import sprawl_item_instance as item_instance
import sprawl_live_inventory as live


OWNER = "owner-1"


def _conn() -> sqlite3.Connection:
    return sqlite3.connect(":memory:")


def _store() -> tuple[sqlite3.Connection, live.LiveInventory]:
    conn = _conn()
    store = live.LiveInventory(conn)
    store.ensure_schema()
    return conn, store


def _counts(conn: sqlite3.Connection) -> tuple[int, int]:
    definitions = conn.execute("SELECT COUNT(*) FROM live_item_definition").fetchone()
    instances = conn.execute("SELECT COUNT(*) FROM live_item_instance").fetchone()
    assert definitions is not None and instances is not None
    return definitions[0], instances[0]


def _snapshot(conn: sqlite3.Connection) -> tuple[list[tuple[object, ...]], list[tuple[object, ...]]]:
    definitions = list(conn.execute("SELECT * FROM live_item_definition ORDER BY definition_id"))
    instances = list(conn.execute("SELECT * FROM live_item_instance ORDER BY item_id"))
    return definitions, instances


def _add_definition(store: live.LiveInventory, **overrides: object) -> dict[str, object]:
    payload = {
        "definition_id": "def-1",
        "name": "Iron ore",
        "definition_type": "material",
        "creator_ref": "creator-1",
        "is_fungible": False,
        "definition_state": "active",
        "active_count": 0,
        "max_supply": None,
        "forge_ref": None,
    }
    payload.update(overrides)
    return store.add_definition(**payload)


def _add_instance(store: live.LiveInventory, **overrides: object) -> dict[str, object]:
    payload = {
        "item_id": "item-1",
        "definition_id": "def-1",
        "owner_subject_id": OWNER,
        "possessor_subject_id": OWNER,
        "created_by_event_id": "evt-1",
        "is_fungible": False,
        "quantity": 1,
        "location_type": "avatar_inventory",
        "location_ref": OWNER,
    }
    payload.update(overrides)
    return store.add_instance(**payload)


def test_create_stores_definition_and_instance() -> None:
    conn, store = _store()
    tables = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    assert set(tables) == {"live_item_definition", "live_item_instance"}
    columns: set[str] = set()
    for table in ("live_item_definition", "live_item_instance"):
        for info in conn.execute(f"PRAGMA table_info({table})"):
            columns.add(info[1])
    for name in columns:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered

    accepted_definition = _add_definition(store)
    accepted_instance = _add_instance(store)
    assert accepted_definition["definition_id"] == "def-1"
    assert accepted_instance["lifecycle"] == "active"
    assert _counts(conn) == (1, 1)

    definition = conn.execute(
        "SELECT * FROM live_item_definition WHERE definition_id = ?", ("def-1",)
    ).fetchone()
    instance = conn.execute(
        "SELECT * FROM live_item_instance WHERE item_id = ?", ("item-1",)
    ).fetchone()
    assert definition is not None and instance is not None
    assert definition[0] == "def-1"
    assert definition[1] == "Iron ore"
    assert definition[5] == "active"
    assert definition[9] == 1
    assert instance[2] == OWNER
    assert instance[8] == "avatar_inventory"
    assert instance[10] == "active"


def test_refused_create_writes_nothing() -> None:
    conn, store = _store()
    assert _counts(conn) == (0, 0)

    try:
        _add_definition(store, definition_state="nope")
    except item_definition.ItemDefinitionError as exc:
        assert exc.code == "bad_state"
    else:
        raise AssertionError("bad_state")
    assert _snapshot(conn) == ([], [])

    try:
        _add_instance(store)
    except item_instance.ItemInstanceError as exc:
        assert exc.code == "definition_missing"
    else:
        raise AssertionError("definition_missing")
    assert _snapshot(conn) == ([], [])

    _add_definition(store, definition_state="deprecated")
    before = _snapshot(conn)
    assert _counts(conn) == (1, 0)
    try:
        _add_instance(store)
    except item_instance.ItemInstanceError as exc:
        assert exc.code == "mint_closed"
    else:
        raise AssertionError("mint_closed")
    assert _snapshot(conn) == before


def test_location_change_keeps_the_owner() -> None:
    conn, store = _store()
    _add_definition(store)
    _add_instance(store)
    moved = store.change_location(
        item_id="item-1",
        to_location_type="container",
        location_ref="bag-1",
        actor_is_owner=True,
    )
    assert moved["owner_subject_id"] == OWNER
    assert moved["owner_changed"] is False
    instance = conn.execute(
        "SELECT owner_subject_id, possessor_subject_id, location_type, location_ref, lifecycle FROM live_item_instance WHERE item_id = ?",
        ("item-1",),
    ).fetchone()
    assert instance == (OWNER, OWNER, "container", "bag-1", "active")


def test_refused_lifecycle_leaves_the_row() -> None:
    conn, store = _store()
    _add_definition(store)
    _add_instance(store)
    store.change_lifecycle(
        item_id="item-1",
        to_state="suspended",
        authorized=True,
        is_fungible_changed=False,
        ordinary_transfer=False,
    )
    before = _snapshot(conn)
    try:
        store.change_lifecycle(
            item_id="item-1",
            to_state="destroyed",
            authorized=False,
            is_fungible_changed=False,
            ordinary_transfer=False,
        )
    except item_instance.ItemInstanceError as exc:
        assert exc.code == "unauthorized"
    else:
        raise AssertionError("unauthorized")
    assert _snapshot(conn) == before
    lifecycle = conn.execute(
        "SELECT lifecycle, owner_subject_id FROM live_item_instance WHERE item_id = ?",
        ("item-1",),
    ).fetchone()
    assert lifecycle == ("suspended", OWNER)


def test_mint_bumps_the_active_count_and_stops_at_the_cap() -> None:
    conn, store = _store()
    _add_definition(store, max_supply=1)
    _add_instance(store)
    assert conn.execute(
        "SELECT active_count FROM live_item_definition WHERE definition_id = 'def-1'"
    ).fetchone() == (1,)
    before = _snapshot(conn)
    try:
        _add_instance(store, item_id="item-2", created_by_event_id="evt-2")
    except item_definition.ItemDefinitionError as exc:
        assert exc.code == "supply_cap"
    else:
        raise AssertionError("supply_cap")
    assert _snapshot(conn) == before

    store.change_lifecycle(
        item_id="item-1",
        to_state="suspended",
        authorized=True,
        is_fungible_changed=False,
        ordinary_transfer=False,
    )
    assert conn.execute(
        "SELECT active_count FROM live_item_definition WHERE definition_id = 'def-1'"
    ).fetchone() == (0,)
    _add_instance(store, item_id="item-2", created_by_event_id="evt-2")
    try:
        store.change_lifecycle(
            item_id="item-1",
            to_state="active",
            authorized=True,
            is_fungible_changed=False,
            ordinary_transfer=False,
        )
    except item_definition.ItemDefinitionError as exc:
        assert exc.code == "supply_cap"
    else:
        raise AssertionError("supply_cap")
    assert conn.execute(
        "SELECT lifecycle FROM live_item_instance WHERE item_id = 'item-1'"
    ).fetchone() == ("suspended",)
    assert conn.execute(
        "SELECT active_count FROM live_item_definition WHERE definition_id = 'def-1'"
    ).fetchone() == (1,)


def test_definition_status_closes_minting_and_keeps_instances() -> None:
    conn, store = _store()
    _add_definition(store)
    _add_instance(store)
    before_instances = conn.execute("SELECT * FROM live_item_instance").fetchall()
    closed = store.change_definition_state(definition_id="def-1", to_state="deprecated")
    assert closed["to_state"] == "deprecated"
    assert closed["may_mint"] is False
    assert closed["instances_unchanged"] is True
    assert closed["instances_destroyed"] is False
    row = conn.execute(
        """
        SELECT definition_state, may_mint, active_count
        FROM live_item_definition
        WHERE definition_id = 'def-1'
        """
    ).fetchone()
    assert row == ("deprecated", 0, 1)
    assert conn.execute("SELECT * FROM live_item_instance").fetchall() == before_instances
    before = _snapshot(conn)
    try:
        _add_instance(store, item_id="item-2", created_by_event_id="evt-2")
    except item_instance.ItemInstanceError as exc:
        assert exc.code == "mint_closed"
    else:
        raise AssertionError("mint_closed")
    try:
        store.change_definition_state(definition_id="def-1", to_state="deprecated")
    except item_definition.ItemDefinitionError as exc:
        assert exc.code == "bad_transition"
    else:
        raise AssertionError("bad_transition")
    try:
        store.change_definition_state(definition_id="missing", to_state="retired")
    except live.LiveInventoryError as exc:
        assert exc.code == "missing"
    else:
        raise AssertionError("missing")
    assert _snapshot(conn) == before
