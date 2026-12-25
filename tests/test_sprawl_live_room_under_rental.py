from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_room_under_rental as live  # noqa: E402
import sprawl_parcel_mutation as mutation  # noqa: E402


COLUMNS = [
    "action",
    "actor",
    "lock_lifted",
]

KEPT = ("presence", "tenant", 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-room-under-rental-")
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
        "rental_active": True,
        "rooms_named": ["room-a"],
        "room_id": "room-a",
        "action": "presence",
        "actor": "tenant",
        "lamports": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_room_under_rental(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT action, actor, lock_lifted
            FROM live_room_under_rental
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


def test_a_room_records_the_action_the_actor_and_the_lock() -> None:
    conn = _private()
    created = _store(conn)
    assert created["action"] == "presence"
    assert created["actor"] == "tenant"
    assert created["lock_lifted"] is False
    assert created["allowed"] is True
    assert created["not_a_rental"] is False
    assert created["not_covered"] is False
    assert created["settles_hold"] is False
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert _tables(conn) == ["live_room_under_rental"]
    assert "live_parcel_reshape" not in _tables(conn)
    assert "live_access_change" not in _tables(conn)
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_room_under_rental)")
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
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, rental_active=True, action="presence", actor="tenant")
    assert again["action"] == "presence"
    assert again["actor"] == "tenant"
    assert again["lock_lifted"] is False
    assert again["allowed"] is True
    assert again["settles_hold"] is False
    assert again["stored"] is False
    assert again["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_room_under_rental").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "rental_active" not in dumped
    assert "settles_hold" not in dumped
    assert "not_a_rental" not in dumped
    assert "not_covered" not in dumped


def test_a_refused_room_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("rented_locked", {"action": "create", "actor": "landlord"}),
        ("rented_locked", {"action": "edit", "actor": "tenant"}),
        ("rented_locked", {"action": "delete", "actor": "landlord"}),
        ("rented_locked", {"action": "archive", "actor": "tenant"}),
        ("rented_locked", {"action": "complete", "actor": "landlord"}),
        ("bad_action", {"action": "paint"}),
        ("bad_action", {"action": ""}),
        ("bad_action", {"action": "unstored-spin"}),
        ("bad_action", {"action": 7}),
        ("bad_action", {"rental_active": "yes"}),
        ("bad_action", {"rental_active": 1}),
        ("bad_action", {"rooms_named": "room-a"}),
        ("bad_action", {"rooms_named": ["room-a", 1]}),
        ("actor_required", {"actor": ""}),
        ("actor_required", {"actor": 7}),
        ("rented_locked", {"action": "edit", "actor": "unstored-actor"}),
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
        room_id="unstored-room",
        action="unstored-hold",
        actor="unstored-actor",
    )
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "unstored-spin" not in dumped
    assert "unstored-hold" not in dumped
    assert "unstored-actor" not in dumped
    assert "unstored-room" not in dumped
    assert "paint" not in dumped
    assert "yes" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "rented_locked", action="edit", actor="landlord")
    _refuses(conn, "bad_action", action="unstored-spin")
    _refuses(conn, "actor_required", actor="")
    _refuses(conn, "holds_sol", holds_sol=True, action="unstored-hold")
    _refuses(conn, "holds_sol", lamports=0)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "unstored-spin" not in _dump(conn)
    assert "unstored-hold" not in _dump(conn)
    assert "unstored-room" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_room_under_rental").fetchone()[0] == 0


def test_each_observation_is_its_own_row() -> None:
    conn = _private()
    present = _store(conn)
    assert present["action"] == "presence"
    assert present["actor"] == "tenant"
    assert present["lock_lifted"] is False
    assert present["allowed"] is True
    assert present["settles_hold"] is False
    assert present["stored"] is False
    chatting = _store(conn, action="chat", actor="landlord")
    assert chatting["action"] == "chat"
    assert chatting["actor"] == "landlord"
    assert chatting["lock_lifted"] is False
    assert chatting["not_covered"] is False
    assert chatting["settles_hold"] is False
    assert chatting["stored"] is False
    assert chatting["writes_balance"] is False
    owned = _store(conn, action="own_object", actor="tenant")
    assert owned["action"] == "own_object"
    assert owned["lock_lifted"] is False
    assert owned["settles_hold"] is False
    assert owned["stored"] is False
    lifted = _store(
        conn,
        rental_active=False,
        action="edit",
        actor="landlord",
    )
    assert lifted["action"] == "edit"
    assert lifted["actor"] == "landlord"
    assert lifted["lock_lifted"] is True
    assert lifted["not_a_rental"] is False
    assert lifted["not_covered"] is False
    assert lifted["settles_hold"] is False
    assert lifted["stored"] is False
    outside = _store(
        conn,
        rooms_named=["room-a"],
        room_id="room-b",
        action="delete",
        actor="visitor",
    )
    assert outside["action"] == "delete"
    assert outside["actor"] == "visitor"
    assert outside["not_covered"] is True
    assert outside["lock_lifted"] is False
    assert outside["settles_hold"] is False
    assert outside["stored"] is False
    empty = _store(
        conn,
        rooms_named=[],
        room_id="room-a",
        action="archive",
        actor="neighbor",
    )
    assert empty["action"] == "archive"
    assert empty["actor"] == "neighbor"
    assert empty["not_a_rental"] is True
    assert empty["not_covered"] is False
    assert empty["lock_lifted"] is False
    assert empty["settles_hold"] is False
    assert empty["stored"] is False
    again = _store(conn, action="chat", actor="landlord")
    assert again["action"] == "chat"
    assert again["lock_lifted"] is False
    assert again["settles_hold"] is False
    assert again["stored"] is False
    _refuses(conn, "rented_locked", action="edit", actor="tenant")
    assert _rows(conn) == [
        ("archive", "neighbor", 0),
        ("chat", "landlord", 0),
        ("delete", "visitor", 0),
        ("edit", "landlord", 1),
        ("own_object", "tenant", 0),
        ("presence", "tenant", 0),
    ]
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "room-b" not in dumped
    assert "rental_active" not in dumped
    assert "settles_hold" not in dumped
    assert "not_a_rental" not in dumped
    assert "not_covered" not in dumped
    assert conn.execute("SELECT COUNT(*) FROM live_room_under_rental").fetchone()[0] == 6


def test_a_later_lock_does_not_rewrite_the_row() -> None:
    conn = _private()
    kept = _store(conn)
    assert kept["action"] == "presence"
    assert kept["actor"] == "tenant"
    assert kept["lock_lifted"] is False
    assert kept["settles_hold"] is False
    assert kept["stored"] is False
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", rental_active=False, action="presence", actor="tenant")
    _refuses(conn, "rented_locked", action="delete", actor="tenant")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [KEPT]
    assert "room-a" not in _dump(conn)


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_room_under_rental (
            action, actor, lock_lifted
        ) VALUES
            ('presence', 'tenant', 1),
            ('chat', 'landlord', 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "rented_locked", action="edit", actor="tenant")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "bad_action", action="unstored-spin")
    assert _dump(conn) == before
    assert "unstored-spin" not in _dump(conn)
    assert conn.total_changes == changes
    same = _store(conn, action="chat", actor="landlord")
    assert same["action"] == "chat"
    assert same["actor"] == "landlord"
    assert same["lock_lifted"] is False
    assert same["settles_hold"] is False
    assert same["stored"] is False
    assert same["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, rental_active=False, action="edit", actor="landlord")
    assert other["action"] == "edit"
    assert other["actor"] == "landlord"
    assert other["lock_lifted"] is True
    assert other["settles_hold"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ("chat", "landlord", 0),
        ("edit", "landlord", 1),
        ("presence", "tenant", 1),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "rented_locked", action="edit", actor="landlord")
    assert "live_room_under_rental" not in _tables(conn)
    kept = _store(conn)
    assert kept["action"] == "presence"
    assert kept["actor"] == "tenant"
    assert kept["lock_lifted"] is False
    assert kept["settles_hold"] is False
    assert kept["stored"] is False
    other = _store(conn, action="chat", actor="landlord")
    assert other["action"] == "chat"
    assert other["lock_lifted"] is False
    assert _rows(conn) == [
        ("chat", "landlord", 0),
        KEPT,
    ]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_room_under_rental SET lock_lifted = 1",
        "DELETE FROM live_room_under_rental",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_room_under_rental_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_room_under_rental(  # type: ignore[misc]
            conn,
            True,
            ["room-a"],
            "room-a",
            "presence",
            "tenant",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("room_under_rental")
    assert _tables(conn) == []


def test_an_action_that_is_not_a_string_is_not_stored() -> None:
    conn = _private()
    created = _store(
        conn,
        rooms_named=[],
        room_id="unstored-room",
        action=7,
        actor="landlord",
    )
    assert created["action"] == 7
    assert created["actor"] == "landlord"
    assert created["not_a_rental"] is True
    assert created["lock_lifted"] is False
    assert created["settles_hold"] is False
    assert created["stored"] is False
    assert _tables(conn) == []
    uncovered = _store(
        conn,
        rooms_named=["room-a"],
        room_id="room-b",
        action=None,
        actor="tenant",
    )
    assert uncovered["action"] is None
    assert uncovered["not_covered"] is True
    assert uncovered["lock_lifted"] is False
    assert uncovered["settles_hold"] is False
    assert _tables(conn) == []
    lifted = _store(conn, rental_active=False, action=7, actor="landlord")
    assert lifted["action"] == 7
    assert lifted["lock_lifted"] is True
    assert lifted["settles_hold"] is False
    assert lifted["stored"] is False
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "unstored-room" not in dumped
    assert "room-a" not in dumped
    assert "room-b" not in dumped


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_room_under_rental.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_parcel_reshape" not in source
    assert "check_parcel_reshape" not in source
    assert "check_walls_for_rent" not in source
    assert "check_parcel_boundary_edit" not in source
    assert "import sprawl_live_parcel_reshape" not in source
    assert "CREATE TABLE IF NOT EXISTS live_parcel_reshape" not in source
    assert "from sprawl_parcel_objects" not in source
    assert "rented_locked" not in source
    assert "bad_action" not in source
    assert "actor_required" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "rental_active INTEGER" not in source
    assert "settles_hold INTEGER" not in source
    assert "not_a_rental INTEGER" not in source
    assert "not_covered INTEGER" not in source
    assert "room_id INTEGER" not in source
    assert "lamports INTEGER" not in source
    assert "listed_by_node" not in source
