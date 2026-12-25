from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_public_entry as live  # noqa: E402
import sprawl_parcel_entry as entry  # noqa: E402


COLUMNS = [
    "parcel_id",
    "room_id",
    "x",
    "y",
    "z",
    "target_present",
    "inside",
    "is_public",
    "arrivals_open",
    "handshake_ok",
    "eligible",
    "listed",
    "used_title",
    "main_parcel_required",
    "listed_by_node",
]

PARCEL = {"parcel_id": "parcel-entry", "x": 0, "y": 0, "z": 0}
KEPT = ("parcel-entry", "", 0, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-public-entry-")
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
        "target": PARCEL,
        "parcel_exists": True,
        "room_exists": False,
        "inside": True,
        "public": True,
        "accepts_arrivals": True,
        "handshake_ok": True,
        "title": "",
        "node_claims_listed": False,
        "main_parcel_id": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_public_entry(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT parcel_id, room_id, x, y, z, target_present, inside,
                   is_public, arrivals_open, handshake_ok, eligible, listed,
                   used_title, main_parcel_required, listed_by_node
            FROM live_public_entry
            ORDER BY parcel_id, room_id, x, y, z
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except entry.ParcelEntryError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_an_eligible_entry_stores_one_row_and_not_the_title() -> None:
    conn = _private()
    created = _store(conn)
    assert created["eligible"] is True
    assert created["listed"] is False
    assert created["used_title"] is False
    assert created["main_parcel_required"] is False
    assert created["stored"] is False
    assert created["listed_by_node"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert _tables(conn) == ["live_public_entry"]
    assert "live_reshape" not in _tables(conn)
    assert "live_teleport" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_public_entry)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert name != "title"
        assert "main_parcel_id" not in name
        assert "claim" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        target={"parcel_id": "parcel-entry", "room_id": "", "x": 0, "y": 0, "z": 0},
        room_exists=True,
        title="Unstored Title",
        node_claims_listed=True,
        main_parcel_id="parcel-private-main",
    )
    assert again["eligible"] is True
    assert again["listed"] is False
    assert again["used_title"] is False
    assert again["main_parcel_required"] is False
    assert again["stored"] is False
    assert again["listed_by_node"] is False
    dumped = _dump(conn)
    assert dumped == before
    assert "Unstored Title" not in dumped
    assert "parcel-private-main" not in dumped
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_public_entry").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]


def test_a_refused_entry_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("no_target", {"target": None}),
        ("target_missing", {"target": {"x": 0, "y": 0, "z": 0}}),
        (
            "target_missing",
            {"target": {"parcel_id": "parcel-entry", "x": 0, "y": 0}},
        ),
        ("target_missing", {"parcel_exists": False}),
        (
            "target_missing",
            {
                "target": {
                    "parcel_id": "parcel-entry",
                    "room_id": "room-missing",
                    "x": 0,
                    "y": 0,
                    "z": 0,
                },
                "room_exists": False,
            },
        ),
        ("not_inside", {"inside": False}),
        ("not_public", {"public": False, "title": "Public Gate"}),
        ("arrivals_closed", {"accepts_arrivals": False}),
        ("handshake_failed", {"handshake_ok": False}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "Public Gate" not in dumped
    assert "parcel-entry" not in dumped
    assert "room-missing" not in dumped

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "no_target", target=None)
    _refuses(conn, "not_public", public=False, title="Public Gate")
    _refuses(conn, "arrivals_closed", accepts_arrivals=False)
    _refuses(conn, "handshake_failed", handshake_ok=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert "Public Gate" not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_public_entry").fetchone()[0] == 0


def test_a_room_and_a_pair_are_separate_rows() -> None:
    conn = _private()
    room = _store(
        conn,
        target={"room_id": "room-lobby", "x": 1, "y": 2, "z": 3},
        parcel_exists=False,
        room_exists=True,
    )
    assert room["eligible"] is True
    assert room["listed"] is False
    assert room["stored"] is False
    pair = _store(
        conn,
        target={
            "parcel_id": "parcel-entry",
            "room_id": "room-lobby",
            "x": 0,
            "y": 0,
            "z": 0,
        },
        parcel_exists=True,
        room_exists=True,
        title="Unstored Title",
        node_claims_listed=True,
        main_parcel_id="parcel-private-main",
    )
    assert pair["eligible"] is True
    assert pair["listed"] is False
    assert pair["used_title"] is False
    assert pair["main_parcel_required"] is False
    assert pair["listed_by_node"] is False
    parcel = _store(conn)
    assert parcel["eligible"] is True
    assert parcel["listed"] is False
    assert _rows(conn) == [
        ("", "room-lobby", 1, 2, 3, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0),
        ("parcel-entry", "", 0, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0),
        (
            "parcel-entry",
            "room-lobby",
            0,
            0,
            0,
            1,
            1,
            1,
            1,
            1,
            1,
            0,
            0,
            0,
            0,
        ),
    ]
    dumped = _dump(conn)
    assert "Unstored Title" not in dumped
    assert "parcel-private-main" not in dumped


def test_a_different_eligibility_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_public_entry (
            parcel_id, room_id, x, y, z, target_present, inside, is_public,
            arrivals_open, handshake_ok, eligible, listed, used_title,
            main_parcel_required, listed_by_node
        ) VALUES
            ('parcel-entry', '', 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0),
            ('parcel-side', '', 3, 0, 0, 1, 1, 0, 1, 1, 1, 0, 0, 0, 0),
            ('parcel-kept', '', 5, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(
        conn,
        "history_rewrite",
        target={"parcel_id": "parcel-side", "x": 3, "y": 0, "z": 0},
    )
    _refuses(
        conn,
        "holds_sol",
        target={"parcel_id": "parcel-kept", "x": 1, "y": 0, "z": 0},
        holds_sol=True,
    )
    _refuses(conn, "not_public", public=False, title="Public Gate")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    same = _store(
        conn,
        target={"parcel_id": "parcel-kept", "x": 5, "y": 0, "z": 0},
        title="Unstored Title",
        node_claims_listed=True,
        main_parcel_id="parcel-private-main",
    )
    assert same["eligible"] is True
    assert same["listed"] is False
    assert same["used_title"] is False
    assert same["listed_by_node"] is False
    assert _dump(conn) == before
    assert "Unstored Title" not in _dump(conn)
    assert conn.total_changes == changes
    other = _store(conn, target={"parcel_id": "parcel-kept", "x": 1, "y": 0, "z": 0})
    assert other["eligible"] is True
    assert other["listed"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ("parcel-entry", "", 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0),
        ("parcel-kept", "", 1, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0),
        ("parcel-kept", "", 5, 0, 0, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0),
        ("parcel-side", "", 3, 0, 0, 1, 1, 0, 1, 1, 1, 0, 0, 0, 0),
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "no_target", target=None)
    assert "live_public_entry" not in _tables(conn)
    kept = _store(conn)
    assert kept["eligible"] is True
    assert kept["listed"] is False
    assert kept["used_title"] is False
    assert kept["listed_by_node"] is False
    other = _store(
        conn,
        target={"room_id": "room-lobby", "x": 1, "y": 2, "z": 3},
        parcel_exists=False,
        room_exists=True,
    )
    assert other["eligible"] is True
    assert other["listed"] is False
    assert _rows(conn) == [
        ("", "room-lobby", 1, 2, 3, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0),
        KEPT,
    ]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_public_entry SET listed = 1",
        "UPDATE live_public_entry SET is_public = 0",
        "DELETE FROM live_public_entry",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_public_entry_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_public_entry(conn, PARCEL, True, False, True, True, True, True)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("public_entry")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_title_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_public_entry.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_parcel_geometry" not in source
    assert "check_teleport" not in source
    assert "check_reshape" not in source
    assert "import sprawl_live_reshape" not in source
    assert "import sprawl_live_teleport" not in source
    assert "CREATE TABLE IF NOT EXISTS live_reshape" not in source
    assert "CREATE TABLE IF NOT EXISTS live_teleport" not in source
    assert "title TEXT" not in source
    assert "main_parcel_id TEXT" not in source
