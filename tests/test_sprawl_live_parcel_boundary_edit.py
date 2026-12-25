from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_parcel_boundary_edit as live  # noqa: E402
import sprawl_parcel_mutation as mutation  # noqa: E402


COLUMNS = [
    "action",
    "actor",
    "key",
    "granted",
    "applied",
]

KEPT = ("add", "human", "parcel.reshape", 0, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-parcel-boundary-edit-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
    ]


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "rental_active": False,
        "for_rent": False,
        "rooms_named": ["room-a"],
        "action": "add",
        "actor": "human",
        "lamports": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_parcel_boundary_edit(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT action, actor, "key", granted, applied
            FROM live_parcel_boundary_edit
            ORDER BY action, actor
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except mutation.ParcelMutationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _without_actor(result: dict[str, object]) -> dict[str, object]:
    kept = dict(result)
    kept.pop("actor")
    return kept


def test_a_boundary_records_the_action_the_actor_and_the_key() -> None:
    conn = _private()
    created = _store(conn)
    assert created["action"] == "add"
    assert created["actor"] == "human"
    assert created["key"] == "parcel.reshape"
    assert created["granted"] is False
    assert created["applied"] is False
    assert created["not_a_rental"] is False
    assert created["not_a_lock"] is False
    assert created["allowed"] is True
    assert created["settles_hold"] is False
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert "cells" not in created
    assert _tables(conn) == ["live_parcel_boundary_edit"]
    assert "live_walls_for_rent" not in _tables(conn)
    assert "live_room_under_rental" not in _tables(conn)
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_parcel_boundary_edit)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "rental" not in lowered
        assert "settle" not in lowered
        assert "room" not in lowered
        assert "cell" not in lowered
        assert "lock" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, actor="human", action="add")
    assert again["action"] == "add"
    assert again["actor"] == "human"
    assert again["key"] == "parcel.reshape"
    assert again["granted"] is False
    assert again["applied"] is False
    assert again["allowed"] is True
    assert again["settles_hold"] is False
    assert again["stored"] is False
    assert again["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert (
        conn.execute("SELECT COUNT(*) FROM live_parcel_boundary_edit").fetchone()[0]
        == 1
    )
    assert _rows(conn) == [KEPT]
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "not_a_rental" not in dumped
    assert "not_a_lock" not in dumped
    assert "settles_hold" not in dumped
    assert "rooms_named" not in dumped
    assert "cells" not in dumped
    assert "for_rent" not in dumped
    assert "rental_active" not in dumped


def test_the_actor_does_not_change_the_decision() -> None:
    conn = _private()
    human = _store(conn, actor="human", action="add")
    agent = _store(conn, actor="agent", action="add")
    assert human["actor"] == "human"
    assert agent["actor"] == "agent"
    assert human["key"] == "parcel.reshape"
    assert agent["key"] == "parcel.reshape"
    assert human["granted"] is False
    assert agent["granted"] is False
    assert human["applied"] is False
    assert agent["applied"] is False
    assert human["allowed"] is True
    assert agent["settles_hold"] is False
    assert human["stored"] is False
    assert _without_actor(human) == _without_actor(agent)
    removed = _store(conn, actor="agent", action="remove")
    assert removed["action"] == "remove"
    assert removed["actor"] == "agent"
    assert removed["key"] == "parcel.reshape"
    assert removed["granted"] is False
    assert removed["applied"] is False
    assert removed["settles_hold"] is False
    assert removed["stored"] is False
    assert _rows(conn) == [
        ("add", "agent", "parcel.reshape", 0, 0),
        ("add", "human", "parcel.reshape", 0, 0),
        ("remove", "agent", "parcel.reshape", 0, 0),
    ]
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "cells" not in dumped
    assert "not_a_rental" not in dumped


def test_a_refused_boundary_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("rented_locked", {"rental_active": True}),
        ("rented_locked", {"rental_active": True, "for_rent": True}),
        ("rented_locked", {"rental_active": True, "actor": "agent", "action": "remove"}),
        ("walls_locked", {"for_rent": True}),
        ("walls_locked", {"for_rent": True, "actor": "agent"}),
        ("bad_action", {"action": "resize"}),
        ("bad_action", {"action": ""}),
        ("bad_action", {"action": "unstored-spin"}),
        ("bad_action", {"action": 7}),
        ("bad_action", {"action": None}),
        ("actor_required", {"actor": ""}),
        ("actor_required", {"actor": 7}),
        ("actor_required", {"actor": None}),
        ("bad_action", {"rental_active": "yes"}),
        ("bad_action", {"rental_active": 1}),
        ("bad_action", {"for_rent": "yes"}),
        ("bad_action", {"for_rent": 1}),
        ("bad_action", {"rooms_named": "room-a"}),
        ("bad_action", {"rooms_named": ["room-a", 1]}),
        ("holds_sol", {"holds_sol": True, "action": "unstored-hold"}),
        ("holds_sol", {"lamports": 0}),
        ("holds_sol", {"holds_sol": 1}),
        ("writes_balance", {"writes_balance": True}),
        ("writes_balance", {"writes_balance": "yes"}),
        ("routes_sol", {"routes_sol": True}),
        ("routes_sol", {"routes_sol": None}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    _refuses(
        conn,
        "holds_sol",
        holds_sol=True,
        rooms_named=[],
        action="unstored-hold",
        actor="unstored-actor",
    )
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "unstored-spin" not in dumped
    assert "unstored-hold" not in dumped
    assert "unstored-actor" not in dumped
    assert "resize" not in dumped
    assert "yes" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "rented_locked", rental_active=True)
    _refuses(conn, "walls_locked", for_rent=True)
    _refuses(conn, "bad_action", action="unstored-spin")
    _refuses(conn, "actor_required", actor="")
    _refuses(conn, "holds_sol", holds_sol=True, action="unstored-hold")
    _refuses(conn, "holds_sol", lamports=0)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "unstored-spin" not in _dump(conn)
    assert "unstored-hold" not in _dump(conn)
    assert conn.total_changes == changes
    assert (
        conn.execute("SELECT COUNT(*) FROM live_parcel_boundary_edit").fetchone()[0]
        == 0
    )


def test_each_observation_is_its_own_row() -> None:
    conn = _private()
    added = _store(conn)
    assert added["action"] == "add"
    assert added["actor"] == "human"
    assert added["key"] == "parcel.reshape"
    assert added["granted"] is False
    assert added["applied"] is False
    assert added["allowed"] is True
    assert added["settles_hold"] is False
    assert added["stored"] is False
    removed = _store(conn, action="remove", actor="human")
    assert removed["action"] == "remove"
    assert removed["actor"] == "human"
    assert removed["key"] == "parcel.reshape"
    assert removed["granted"] is False
    assert removed["applied"] is False
    assert removed["settles_hold"] is False
    assert removed["stored"] is False
    agent = _store(conn, action="add", actor="agent")
    assert agent["action"] == "add"
    assert agent["actor"] == "agent"
    assert agent["granted"] is False
    assert agent["applied"] is False
    assert agent["settles_hold"] is False
    assert agent["stored"] is False
    opened = _store(
        conn,
        rental_active=True,
        for_rent=True,
        rooms_named=[],
        action="remove",
        actor="agent",
    )
    assert opened["action"] == "remove"
    assert opened["actor"] == "agent"
    assert opened["key"] == "parcel.reshape"
    assert opened["granted"] is False
    assert opened["applied"] is False
    assert opened["not_a_rental"] is True
    assert opened["not_a_lock"] is True
    assert opened["settles_hold"] is False
    assert opened["stored"] is False
    again = _store(conn, action="add", actor="human")
    assert again["action"] == "add"
    assert again["actor"] == "human"
    assert again["granted"] is False
    assert again["applied"] is False
    assert again["settles_hold"] is False
    assert again["stored"] is False
    _refuses(conn, "rented_locked", rental_active=True, action="add", actor="human")
    _refuses(conn, "walls_locked", for_rent=True, action="remove", actor="human")
    assert _rows(conn) == [
        ("add", "agent", "parcel.reshape", 0, 0),
        ("add", "human", "parcel.reshape", 0, 0),
        ("remove", "agent", "parcel.reshape", 0, 0),
        ("remove", "human", "parcel.reshape", 0, 0),
    ]
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "not_a_rental" not in dumped
    assert "not_a_lock" not in dumped
    assert "settles_hold" not in dumped
    assert "rooms_named" not in dumped
    assert "cells" not in dumped
    assert (
        conn.execute("SELECT COUNT(*) FROM live_parcel_boundary_edit").fetchone()[0]
        == 4
    )


def test_an_empty_room_list_stores_the_action_and_does_not_rewrite() -> None:
    conn = _private()
    opened = _store(
        conn,
        rental_active=True,
        for_rent=True,
        rooms_named=[],
        action="add",
        actor="human",
    )
    assert opened["action"] == "add"
    assert opened["actor"] == "human"
    assert opened["key"] == "parcel.reshape"
    assert opened["granted"] is False
    assert opened["applied"] is False
    assert opened["not_a_rental"] is True
    assert opened["not_a_lock"] is True
    assert opened["allowed"] is True
    assert opened["settles_hold"] is False
    assert opened["stored"] is False
    assert _rows(conn) == [KEPT]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, rental_active=False, for_rent=False, rooms_named=["room-a"])
    assert again["action"] == "add"
    assert again["actor"] == "human"
    assert again["not_a_rental"] is False
    assert again["not_a_lock"] is False
    assert again["granted"] is False
    assert again["applied"] is False
    assert again["settles_hold"] is False
    assert again["stored"] is False
    _refuses(conn, "rented_locked", rental_active=True)
    _refuses(conn, "walls_locked", for_rent=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [KEPT]
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "not_a_rental" not in dumped
    assert "cells" not in dumped


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_parcel_boundary_edit (
            action, actor, "key", granted, applied
        ) VALUES
            ('add', 'human', 'parcel.reshape', 1, 0),
            ('remove', 'agent', 'other.key', 0, 0),
            ('add', 'agent', 'parcel.reshape', 0, 0),
            ('remove', 'landlord', 'parcel.reshape', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "history_rewrite", action="remove", actor="agent")
    _refuses(conn, "history_rewrite", action="remove", actor="landlord")
    _refuses(conn, "rented_locked", rental_active=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "bad_action", action="unstored-spin")
    assert _dump(conn) == before
    assert "unstored-spin" not in _dump(conn)
    assert conn.total_changes == changes
    same = _store(conn, action="add", actor="agent")
    assert same["action"] == "add"
    assert same["actor"] == "agent"
    assert same["key"] == "parcel.reshape"
    assert same["granted"] is False
    assert same["applied"] is False
    assert same["settles_hold"] is False
    assert same["stored"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, action="remove", actor="human")
    assert other["action"] == "remove"
    assert other["actor"] == "human"
    assert other["key"] == "parcel.reshape"
    assert other["granted"] is False
    assert other["applied"] is False
    assert other["settles_hold"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ("add", "agent", "parcel.reshape", 0, 0),
        ("add", "human", "parcel.reshape", 1, 0),
        ("remove", "agent", "other.key", 0, 0),
        ("remove", "human", "parcel.reshape", 0, 0),
        ("remove", "landlord", "parcel.reshape", 0, 1),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "rented_locked", rental_active=True)
    assert "live_parcel_boundary_edit" not in _tables(conn)
    kept = _store(conn)
    assert kept["action"] == "add"
    assert kept["actor"] == "human"
    assert kept["key"] == "parcel.reshape"
    assert kept["granted"] is False
    assert kept["applied"] is False
    assert kept["settles_hold"] is False
    assert kept["stored"] is False
    other = _store(conn, action="remove", actor="agent")
    assert other["action"] == "remove"
    assert other["actor"] == "agent"
    assert other["granted"] is False
    assert other["applied"] is False
    assert _rows(conn) == [
        KEPT,
        ("remove", "agent", "parcel.reshape", 0, 0),
    ]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_parcel_boundary_edit SET granted = 1",
        "DELETE FROM live_parcel_boundary_edit",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_parcel_boundary_edit_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_parcel_boundary_edit(  # type: ignore[misc]
            conn,
            False,
            False,
            ["room-a"],
            "add",
            "human",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("parcel_boundary_edit")
    assert _tables(conn) == []


def test_an_action_that_is_not_a_string_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "bad_action", action=7)
    _refuses(conn, "bad_action", rooms_named=[], action=None, actor="human")
    _refuses(conn, "actor_required", actor=7, action="remove")
    _refuses(
        conn,
        "bad_action",
        rental_active=True,
        for_rent=True,
        rooms_named=[],
        action=7,
        actor="unstored-actor",
    )
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "unstored-actor" not in dumped
    assert "room-a" not in dumped


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_parcel_boundary_edit.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_walls_for_rent" not in source
    assert "check_walls_for_rent" not in source
    assert "check_room_under_rental" not in source
    assert "check_parcel_reshape" not in source
    assert "import sprawl_live_walls_for_rent" not in source
    assert "CREATE TABLE IF NOT EXISTS live_walls_for_rent" not in source
    assert "from sprawl_parcel_objects" not in source
    assert "rented_locked" not in source
    assert "walls_locked" not in source
    assert "bad_action" not in source
    assert "actor_required" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "rental_active INTEGER" not in source
    assert "for_rent INTEGER" not in source
    assert "not_a_rental INTEGER" not in source
    assert "not_a_lock INTEGER" not in source
    assert "settles_hold INTEGER" not in source
    assert "rooms_named INTEGER" not in source
    assert "cells INTEGER" not in source
    assert "lamports INTEGER" not in source
    assert "listed_by_node" not in source
