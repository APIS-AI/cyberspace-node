from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_access_change as live  # noqa: E402
import sprawl_parcel_objects as parcel_objects  # noqa: E402


COLUMNS = [
    "returned_object_ids",
    "steps",
    "committed",
]

STEPS = '["evaluate","eject","return","commit"]'
KEPT = ('["guest-chair","guest-wall"]', STEPS, 0)
EMPTY = ("[]", STEPS, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-access-change-")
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


def _obj(object_id: object, owner_id: str) -> dict[str, object]:
    return {
        "object_id": object_id,
        "owner_id": owner_id,
    }


def _source() -> list[dict[str, object]]:
    return [
        _obj("guest-chair", "guest-1"),
        _obj("guest-wall", "guest-1"),
        _obj("tenant-lamp", "tenant-1"),
        _obj("owner-sofa", "owner-1"),
        _obj("kept-stool", "visitor-1"),
    ]


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "ejected_user_ids": ["guest-1", "tenant-1", "owner-1"],
        "parcel_owner_id": "owner-1",
        "tenant_id": "tenant-1",
        "rental_active": True,
        "objects": _source(),
        "vault_ready": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_access_change(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT returned_object_ids, steps, committed
            FROM live_access_change
            ORDER BY returned_object_ids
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
        "tenant-lamp",
        "owner-sofa",
        "kept-stool",
        "guest-1",
        "tenant-1",
        "owner-1",
        "visitor-1",
        "Unstored Tenant",
        "Unstored Owner",
    ):
        assert token not in dumped


def test_an_access_change_records_the_ids_the_steps_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created["returned_object_ids"] == ["guest-chair", "guest-wall"]
    assert created["steps"] == ["evaluate", "eject", "return", "commit"]
    assert created["committed"] is False
    assert created["stored"] is False
    assert created["holds_sol"] is False
    assert created["writes_balance"] is False
    assert created["routes_sol"] is False
    assert created["destroyed"] is False
    assert created["orphaned"] is False
    assert _tables(conn) == ["live_access_change"]
    assert "live_rental_end_objects" not in _tables(conn)
    names = [
        row[1] for row in conn.execute("PRAGMA table_info(live_access_change)")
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
            _obj("owner-sofa", "owner-1"),
            _obj("guest-chair", "guest-1"),
            _obj("tenant-lamp", "tenant-1"),
            _obj("kept-stool", "visitor-1"),
            _obj("guest-wall", "guest-1"),
        ],
    )
    assert again["returned_object_ids"] == ["guest-chair", "guest-wall"]
    assert again["steps"] == ["evaluate", "eject", "return", "commit"]
    assert again["committed"] is False
    assert again["stored"] is False
    assert again["writes_balance"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_access_change").fetchone()[0] == 1
    assert _rows(conn) == [KEPT]
    _stays_out(_dump(conn))

    fresh = _private()
    skipped = _store(
        fresh,
        objects=[
            _obj(7, "guest-1"),
            _obj("guest-chair", "guest-1"),
        ],
    )
    assert skipped["returned_object_ids"] == [7, "guest-chair"]
    assert skipped["steps"] == ["evaluate", "eject", "return", "commit"]
    assert skipped["committed"] is False
    assert skipped["stored"] is False
    assert skipped["writes_balance"] is False
    assert _tables(fresh) == []
    lone = _store(fresh, objects=[_obj(None, "guest-1")])
    assert lone["returned_object_ids"] == [None]
    assert lone["committed"] is False
    assert lone["stored"] is False
    assert _tables(fresh) == []


def test_a_refused_access_change_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("vault_required", {"vault_ready": False}),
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
    _refuses(conn, "vault_required", vault_ready=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    skipped = _store(conn, objects=[_obj(7, "guest-1")])
    assert skipped["returned_object_ids"] == [7]
    assert skipped["committed"] is False
    assert skipped["stored"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_access_change").fetchone()[0] == 0


def test_the_owner_and_an_active_tenant_stay_off_the_row() -> None:
    conn = _private()
    kept = _store(conn)
    assert kept["returned_object_ids"] == ["guest-chair", "guest-wall"]
    assert kept["committed"] is False
    assert kept["stored"] is False
    empty = _store(
        conn,
        ejected_user_ids=["tenant-1", "owner-1"],
        objects=[
            _obj("Unstored Tenant", "tenant-1"),
            _obj("Unstored Owner", "owner-1"),
        ],
        vault_ready=False,
    )
    assert empty["returned_object_ids"] == []
    assert empty["steps"] == ["evaluate", "eject", "return", "commit"]
    assert empty["committed"] is False
    assert empty["stored"] is False
    assert empty["holds_sol"] is False
    assert empty["writes_balance"] is False
    after = _store(
        conn,
        ejected_user_ids=["tenant-1"],
        rental_active=False,
        objects=[_obj("tenant-chair", "tenant-1")],
        vault_ready=True,
    )
    assert after["returned_object_ids"] == ["tenant-chair"]
    assert after["committed"] is False
    assert after["stored"] is False
    assert after["writes_balance"] is False
    same = _store(conn, objects=_source())
    assert same["returned_object_ids"] == ["guest-chair", "guest-wall"]
    assert same["committed"] is False
    assert same["stored"] is False
    assert _rows(conn) == [
        KEPT,
        ('["tenant-chair"]', STEPS, 0),
        EMPTY,
    ]
    dumped = _dump(conn)
    _stays_out(dumped)
    assert "Unstored Tenant" not in dumped
    assert "Unstored Owner" not in dumped
    assert conn.execute("SELECT COUNT(*) FROM live_access_change").fetchone()[0] == 3


def test_a_different_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_access_change (
            returned_object_ids, steps, committed
        ) VALUES
            ('["guest-chair","guest-wall"]', '["commit"]', 1),
            ('["kept-1"]', '["evaluate","eject","return","commit"]', 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "vault_required", vault_ready=False)
    _refuses(conn, "holds_sol", holds_sol=True)
    skipped = _store(conn, objects=[_obj(7, "guest-1")])
    assert skipped["returned_object_ids"] == [7]
    assert skipped["committed"] is False
    assert skipped["stored"] is False
    same = _store(conn, objects=[_obj("kept-1", "guest-1")])
    assert same["returned_object_ids"] == ["kept-1"]
    assert same["steps"] == ["evaluate", "eject", "return", "commit"]
    assert same["committed"] is False
    assert same["stored"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ('["guest-chair","guest-wall"]', '["commit"]', 1),
        ('["kept-1"]', STEPS, 0),
    ]

    fresh = _private()
    live.ensure_schema(fresh)
    fresh.execute(
        """
        INSERT INTO live_access_change (
            returned_object_ids, steps, committed
        ) VALUES ('["guest-chair","guest-wall"]', ?, 0)
        """,
        (STEPS,),
    )
    before_fresh = _dump(fresh)
    changes_fresh = fresh.total_changes
    same_fresh = _store(
        fresh,
        objects=[
            _obj("owner-sofa", "owner-1"),
            _obj("guest-chair", "guest-1"),
            _obj("guest-wall", "guest-1"),
        ],
    )
    assert same_fresh["returned_object_ids"] == ["guest-chair", "guest-wall"]
    assert same_fresh["committed"] is False
    assert same_fresh["stored"] is False
    assert same_fresh["writes_balance"] is False
    assert _dump(fresh) == before_fresh
    assert fresh.total_changes == changes_fresh
    assert "owner-sofa" not in _dump(fresh)


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "vault_required", vault_ready=False)
    assert "live_access_change" not in _tables(conn)
    kept = _store(conn)
    assert kept["returned_object_ids"] == ["guest-chair", "guest-wall"]
    assert kept["committed"] is False
    assert kept["stored"] is False
    assert _rows(conn) == [KEPT]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_access_change SET committed = 1",
        "DELETE FROM live_access_change",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_access_change_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_access_change(conn, ["guest-1"], "owner-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("access_change")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_access_change.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_rental_end_objects" not in source
    assert "check_rental_end_objects" not in source
    assert "import sprawl_live_rental_end_objects" not in source
    assert "CREATE TABLE IF NOT EXISTS live_rental_end_objects" not in source
    assert "check_parcel_reshape" not in source
    assert "missing_renter" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "room_id TEXT" not in source
    assert "kind TEXT" not in source
    assert "owner_id TEXT" not in source
    assert "tenant_id TEXT" not in source
    assert "parcel_owner_id TEXT" not in source
    assert "vault_ready INTEGER" not in source
    assert "ejected_user_ids TEXT" not in source
    assert "rental_active INTEGER" not in source
