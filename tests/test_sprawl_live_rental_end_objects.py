from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_rental_end_objects as live  # noqa: E402
import sprawl_parcel_objects as parcel_objects  # noqa: E402


COLUMNS = [
    "renter_id",
    "returned_object_ids",
]

KEPT = ("renter-1", '["chair-1","rug-1"]')


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-rental-end-objects-")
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


def _obj(
    object_id: object,
    owner_id: str,
    *,
    kind: str = "chair",
    covered: object = True,
    room_id: str = "room-1",
) -> dict[str, object]:
    return {
        "object_id": object_id,
        "owner_id": owner_id,
        "room_id": room_id,
        "kind": kind,
        "covered": covered,
    }


def _source() -> list[dict[str, object]]:
    return [
        _obj("chair-1", "renter-1", kind="chair", covered=True),
        _obj("wall-1", "renter-1", kind="wall", covered=True),
        _obj("lamp-1", "other-1", kind="lamp", covered=True),
        _obj("table-1", "renter-1", kind="table", covered=False),
        _obj("rug-1", "renter-1", room_id="room-2", kind="rug", covered=True),
    ]


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "renter_id": "renter-1",
        "objects": _source(),
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_rental_end_objects(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT renter_id, returned_object_ids
            FROM live_rental_end_objects
            ORDER BY renter_id
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except parcel_objects.ParcelObjectError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _stays_out(dumped: str) -> None:
    for token in (
        "wall-1",
        "lamp-1",
        "table-1",
        "other-1",
        "room-2",
        "Unstored Wall",
        "Unstored Other",
    ):
        assert token not in dumped


def test_a_rental_end_records_the_returned_ids_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created["returned_object_ids"] == ["chair-1", "rug-1"]
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert created["destroyed"] is False
    assert created["orphaned"] is False
    assert _tables(conn) == ["live_rental_end_objects"]
    assert "live_foreign_return" not in _tables(conn)
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_rental_end_objects)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        objects=[
            _obj("wall-9", "renter-1", kind="wall", covered=True),
            _obj("chair-1", "renter-1", kind="chair", covered=True),
            _obj("lamp-9", "other-9", kind="lamp", covered=True),
            _obj("table-9", "renter-1", kind="table", covered=False),
            _obj("rug-1", "renter-1", room_id="room-9", kind="rug", covered=True),
        ],
    )
    assert again["returned_object_ids"] == ["chair-1", "rug-1"]
    assert again["stored"] is False
    assert again["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_rental_end_objects").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]
    _stays_out(_dump(conn))
    assert "wall-9" not in _dump(conn)
    assert "lamp-9" not in _dump(conn)
    assert "other-9" not in _dump(conn)
    assert "room-9" not in _dump(conn)

    fresh = _private()
    skipped = _store(
        fresh,
        objects=[
            _obj(7, "renter-1", kind="chair", covered=True),
            _obj("chair-1", "renter-1"),
        ],
    )
    assert skipped["returned_object_ids"] == [7, "chair-1"]
    assert skipped["stored"] is False
    assert skipped["writes_balance"] is False
    assert _tables(fresh) == []
    lone = _store(fresh, objects=[_obj(None, "renter-1")])
    assert lone["returned_object_ids"] == [None]
    assert lone["stored"] is False
    assert _tables(fresh) == []


def test_a_refused_rental_end_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("missing_renter", {"renter_id": ""}),
        ("missing_renter", {"renter_id": None}),
        ("missing_renter", {"renter_id": 1}),
        ("missing_renter", {"renter_id": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
        ("holds_sol", {"holds_sol": 1}),
        ("writes_balance", {"writes_balance": "yes"}),
        ("routes_sol", {"routes_sol": None}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "yes" not in dumped
    _stays_out(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "missing_renter", renter_id="")
    _refuses(conn, "missing_renter", renter_id=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    skipped = _store(conn, objects=[_obj(7, "renter-1")])
    assert skipped["returned_object_ids"] == [7]
    assert skipped["stored"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_rental_end_objects").fetchone()[0] == 0


def test_walls_and_other_owners_stay_off_the_row() -> None:
    conn = _private()
    kept = _store(conn)
    assert kept["returned_object_ids"] == ["chair-1", "rug-1"]
    assert kept["stored"] is False
    empty = _store(conn, renter_id="renter-2", objects=[])
    assert empty["returned_object_ids"] == []
    assert empty["stored"] is False
    assert empty["holds_sol"] is False
    assert empty["writes_balance"] is False
    walls = _store(
        conn,
        renter_id="renter-3",
        objects=[
            _obj("Unstored Wall", "renter-3", kind="wall", covered=True),
            _obj("Unstored Other", "other-3", kind="lamp", covered=True),
            _obj("bare-1", "renter-3", kind="table", covered=False),
        ],
    )
    assert walls["returned_object_ids"] == []
    assert walls["stored"] is False
    assert walls["writes_balance"] is False
    same = _store(conn, objects=_source())
    assert same["returned_object_ids"] == ["chair-1", "rug-1"]
    assert same["stored"] is False
    assert _rows(conn) == [
        KEPT,
        ("renter-2", "[]"),
        ("renter-3", "[]"),
    ]
    dumped = _dump(conn)
    _stays_out(dumped)
    assert "bare-1" not in dumped
    assert "other-3" not in dumped
    assert conn.execute("SELECT COUNT(*) FROM live_rental_end_objects").fetchone()[0] == 3


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_rental_end_objects (
            renter_id, returned_object_ids
        ) VALUES
            ('renter-1', '["rug-1","chair-1"]'),
            ('renter-9', '["kept-1"]')
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "missing_renter", renter_id="")
    _refuses(conn, "holds_sol", holds_sol=True)
    skipped = _store(conn, objects=[_obj(7, "renter-1")])
    assert skipped["returned_object_ids"] == [7]
    assert skipped["stored"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("renter-1", '["rug-1","chair-1"]'),
        ("renter-9", '["kept-1"]'),
    ]

    fresh = _private()
    live.ensure_schema(fresh)
    fresh.execute(
        """
        INSERT INTO live_rental_end_objects (
            renter_id, returned_object_ids
        ) VALUES ('renter-1', '["chair-1","rug-1"]')
        """
    )
    before_fresh = _dump(fresh)
    changes_fresh = fresh.total_changes
    same = _store(
        fresh,
        objects=[
            _obj("wall-1", "renter-1", kind="wall", covered=True),
            _obj("chair-1", "renter-1"),
            _obj("rug-1", "renter-1", kind="rug"),
        ],
    )
    assert same["returned_object_ids"] == ["chair-1", "rug-1"]
    assert same["stored"] is False
    assert same["writes_balance"] is False
    assert _dump(fresh) == before_fresh
    assert fresh.total_changes == changes_fresh
    assert "wall-1" not in _dump(fresh)


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "missing_renter", renter_id="")
    assert "live_rental_end_objects" not in _tables(conn)
    kept = _store(conn)
    assert kept["returned_object_ids"] == ["chair-1", "rug-1"]
    assert kept["stored"] is False
    assert _rows(conn) == [KEPT]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_rental_end_objects SET returned_object_ids = '[]'",
        "DELETE FROM live_rental_end_objects",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_rental_end_objects_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_rental_end_objects(conn, "renter-1", [])  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("rental_end")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_rental_end_objects.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_foreign_return" not in source
    assert "check_foreign_return" not in source
    assert "import sprawl_live_foreign_return" not in source
    assert "CREATE TABLE IF NOT EXISTS live_foreign_return" not in source
    assert "check_access_change" not in source
    assert "missing_key" not in source
    assert "vault_required" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "room_id TEXT" not in source
    assert "kind TEXT" not in source
    assert "covered INTEGER" not in source
    assert "owner_id TEXT" not in source
    assert "wall_locked" not in source
