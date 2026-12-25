from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_walls_for_rent as live  # noqa: E402
import sprawl_parcel_mutation as mutation  # noqa: E402


COLUMNS = [
    "action",
    "field",
    "wall_object",
]

KEPT = ("title", "null", 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-walls-for-rent-")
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
        "walls_locked": True,
        "rooms_named": ["room-a"],
        "action": "title",
        "field": None,
        "lamports": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_walls_for_rent(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT action, field, wall_object
            FROM live_walls_for_rent
            ORDER BY action, field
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


def test_walls_record_the_action_the_field_and_that_it_was_not_a_wall_object() -> None:
    conn = _private()
    created = _store(conn)
    assert created["action"] == "title"
    assert created["field"] is None
    assert created["wall_object"] is False
    assert created["allowed"] is True
    assert created["settles_hold"] is False
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert _tables(conn) == ["live_walls_for_rent"]
    assert "live_room_under_rental" not in _tables(conn)
    assert "live_parcel_reshape" not in _tables(conn)
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_walls_for_rent)")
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
    again = _store(conn, walls_locked=False, action="title", field=None)
    assert again["action"] == "title"
    assert again["field"] is None
    assert again["wall_object"] is False
    assert again["allowed"] is True
    assert again["settles_hold"] is False
    assert again["stored"] is False
    assert again["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_walls_for_rent").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "walls_locked" not in dumped
    assert "settles_hold" not in dumped
    assert "rooms_named" not in dumped


def test_a_refused_wall_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("walls_locked", {"action": "thickness"}),
        ("walls_locked", {"action": "bounds"}),
        ("walls_locked", {"action": "boundary"}),
        ("walls_locked", {"action": "create"}),
        ("walls_locked", {"action": "delete"}),
        ("walls_locked", {"action": "archive"}),
        ("walls_locked", {"action": "complete"}),
        ("walls_locked", {"action": "wall_object"}),
        ("walls_locked", {"action": "move", "field": "wall"}),
        ("walls_locked", {"action": "create", "field": "wall"}),
        ("walls_locked", {"action": "change", "field": "wall"}),
        ("walls_locked", {"action": "remove", "field": "wall"}),
        ("walls_locked", {"action": "edit", "field": "thickness"}),
        ("walls_locked", {"action": "edit", "field": "bounds"}),
        ("bad_action", {"action": "paint"}),
        ("bad_action", {"action": ""}),
        ("bad_action", {"action": "unstored-spin"}),
        ("bad_action", {"action": 7}),
        ("bad_action", {"action": "edit"}),
        ("bad_action", {"action": "edit", "field": "chair"}),
        ("bad_action", {"walls_locked": "yes"}),
        ("bad_action", {"walls_locked": 1}),
        ("bad_action", {"rooms_named": "room-a"}),
        ("bad_action", {"rooms_named": ["room-a", 1]}),
        ("not_a_lock", {"rooms_named": []}),
        ("not_a_lock", {"walls_locked": False, "rooms_named": []}),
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
        field="unstored-field",
    )
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "unstored-spin" not in dumped
    assert "unstored-hold" not in dumped
    assert "unstored-field" not in dumped
    assert "paint" not in dumped
    assert "yes" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "walls_locked", action="thickness")
    _refuses(conn, "bad_action", action="unstored-spin")
    _refuses(conn, "not_a_lock", rooms_named=[])
    _refuses(conn, "holds_sol", holds_sol=True, action="unstored-hold")
    _refuses(conn, "holds_sol", lamports=0)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "unstored-spin" not in _dump(conn)
    assert "unstored-hold" not in _dump(conn)
    assert "unstored-field" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_walls_for_rent").fetchone()[0] == 0


def test_each_observation_is_its_own_row() -> None:
    conn = _private()
    title = _store(conn)
    assert title["action"] == "title"
    assert title["field"] is None
    assert title["wall_object"] is False
    assert title["allowed"] is True
    assert title["settles_hold"] is False
    assert title["stored"] is False
    purpose = _store(conn, action="purpose")
    assert purpose["action"] == "purpose"
    assert purpose["field"] is None
    assert purpose["wall_object"] is False
    assert purpose["settles_hold"] is False
    assert purpose["stored"] is False
    chatting = _store(conn, action="chat")
    assert chatting["action"] == "chat"
    assert chatting["wall_object"] is False
    assert chatting["settles_hold"] is False
    assert chatting["stored"] is False
    present = _store(conn, action="presence")
    assert present["action"] == "presence"
    assert present["wall_object"] is False
    chair = _store(conn, action="move", field="chair")
    assert chair["action"] == "move"
    assert chair["field"] == "chair"
    assert chair["wall_object"] is False
    assert chair["settles_hold"] is False
    assert chair["stored"] is False
    edited = _store(conn, action="edit", field="purpose")
    assert edited["action"] == "edit"
    assert edited["field"] == "purpose"
    assert edited["wall_object"] is False
    assert edited["settles_hold"] is False
    assert edited["stored"] is False
    made = _store(conn, action="create", field="lamp")
    assert made["action"] == "create"
    assert made["field"] == "lamp"
    assert made["wall_object"] is False
    assert made["settles_hold"] is False
    blank = _store(conn, action="privacy", field="")
    assert blank["action"] == "privacy"
    assert blank["field"] == ""
    assert blank["wall_object"] is False
    opened = _store(conn, walls_locked=False, action="thickness")
    assert opened["action"] == "thickness"
    assert opened["field"] is None
    assert opened["wall_object"] is False
    assert opened["settles_hold"] is False
    assert opened["stored"] is False
    named_wall = _store(conn, walls_locked=False, action="move", field="wall")
    assert named_wall["action"] == "move"
    assert named_wall["field"] == "wall"
    assert named_wall["wall_object"] is False
    assert named_wall["settles_hold"] is False
    assert named_wall["stored"] is False
    again = _store(conn, action="chat")
    assert again["action"] == "chat"
    assert again["wall_object"] is False
    assert again["settles_hold"] is False
    assert again["stored"] is False
    _refuses(conn, "walls_locked", action="delete")
    _refuses(conn, "walls_locked", action="wall_object")
    assert _rows(conn) == [
        ("chat", "null", 0),
        ("create", '"lamp"', 0),
        ("edit", '"purpose"', 0),
        ("move", '"chair"', 0),
        ("move", '"wall"', 0),
        ("presence", "null", 0),
        ("privacy", '""', 0),
        ("purpose", "null", 0),
        ("thickness", "null", 0),
        ("title", "null", 0),
    ]
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "walls_locked" not in dumped
    assert "settles_hold" not in dumped
    assert "rooms_named" not in dumped
    assert conn.execute("SELECT COUNT(*) FROM live_walls_for_rent").fetchone()[0] == 10


def test_unlocking_the_same_field_does_not_rewrite_the_row() -> None:
    conn = _private()
    kept = _store(conn)
    assert kept["action"] == "title"
    assert kept["field"] is None
    assert kept["wall_object"] is False
    assert kept["settles_hold"] is False
    assert kept["stored"] is False
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, walls_locked=False, action="title")
    assert again["action"] == "title"
    assert again["wall_object"] is False
    assert again["settles_hold"] is False
    assert again["stored"] is False
    _refuses(conn, "walls_locked", action="thickness")
    _refuses(conn, "not_a_lock", rooms_named=[])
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
        INSERT INTO live_walls_for_rent (
            action, field, wall_object
        ) VALUES
            ('title', 'null', 1),
            ('chat', 'null', 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "walls_locked", action="bounds")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "bad_action", action="unstored-spin")
    assert _dump(conn) == before
    assert "unstored-spin" not in _dump(conn)
    assert conn.total_changes == changes
    same = _store(conn, action="chat")
    assert same["action"] == "chat"
    assert same["field"] is None
    assert same["wall_object"] is False
    assert same["settles_hold"] is False
    assert same["stored"] is False
    assert same["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, walls_locked=False, action="thickness")
    assert other["action"] == "thickness"
    assert other["field"] is None
    assert other["wall_object"] is False
    assert other["settles_hold"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ("chat", "null", 0),
        ("thickness", "null", 0),
        ("title", "null", 1),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "walls_locked", action="thickness")
    assert "live_walls_for_rent" not in _tables(conn)
    kept = _store(conn)
    assert kept["action"] == "title"
    assert kept["field"] is None
    assert kept["wall_object"] is False
    assert kept["settles_hold"] is False
    assert kept["stored"] is False
    other = _store(conn, action="chat")
    assert other["action"] == "chat"
    assert other["wall_object"] is False
    assert _rows(conn) == [
        ("chat", "null", 0),
        KEPT,
    ]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_walls_for_rent SET wall_object = 1",
        "DELETE FROM live_walls_for_rent",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_walls_for_rent_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_walls_for_rent(  # type: ignore[misc]
            conn,
            True,
            ["room-a"],
            "title",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("walls_for_rent")
    assert _tables(conn) == []


def test_an_action_that_is_not_a_string_is_not_stored() -> None:
    conn = _private()
    created = _store(
        conn,
        walls_locked=False,
        rooms_named=["room-a"],
        action=7,
        field=None,
    )
    assert created["action"] == 7
    assert created["field"] is None
    assert created["wall_object"] is False
    assert created["allowed"] is True
    assert created["settles_hold"] is False
    assert created["stored"] is False
    assert _tables(conn) == []
    missing = _store(
        conn,
        walls_locked=False,
        action=None,
        field="chair",
    )
    assert missing["action"] is None
    assert missing["field"] == "chair"
    assert missing["wall_object"] is False
    assert missing["settles_hold"] is False
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "chair" not in dumped


def test_a_field_that_is_not_a_string_is_not_stored() -> None:
    conn = _private()
    created = _store(conn, action="title", field=7)
    assert created["action"] == "title"
    assert created["field"] == 7
    assert created["wall_object"] is False
    assert created["allowed"] is True
    assert created["settles_hold"] is False
    assert created["stored"] is False
    assert _tables(conn) == []
    opened = _store(conn, walls_locked=False, action="thickness", field=["bounds"])
    assert opened["action"] == "thickness"
    assert opened["field"] == ["bounds"]
    assert opened["wall_object"] is False
    assert opened["settles_hold"] is False
    assert opened["stored"] is False
    assert _tables(conn) == []
    kept = _store(conn, action="purpose", field=None)
    assert kept["action"] == "purpose"
    assert kept["field"] is None
    assert kept["wall_object"] is False
    assert _rows(conn) == [("purpose", "null", 0)]
    dumped = _dump(conn)
    assert "room-a" not in dumped
    assert "bounds" not in dumped


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_walls_for_rent.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_room_under_rental" not in source
    assert "check_room_under_rental" not in source
    assert "check_parcel_reshape" not in source
    assert "check_parcel_boundary_edit" not in source
    assert "import sprawl_live_room_under_rental" not in source
    assert "CREATE TABLE IF NOT EXISTS live_room_under_rental" not in source
    assert "from sprawl_parcel_objects" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "walls_locked INTEGER" not in source
    assert "settles_hold INTEGER" not in source
    assert "rooms_named INTEGER" not in source
    assert "lamports INTEGER" not in source
    assert "listed_by_node" not in source
