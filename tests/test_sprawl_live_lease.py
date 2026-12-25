from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_lease as live
import sprawl_trade_lease as lease


OWNER = "owner-1"
LESSEE = "lessee-1"
COLUMNS = [
    "lease_id",
    "owner_subject_id",
    "lessee_subject_id",
    "asset_refs",
    "lease_scope",
    "status",
    "started_at",
    "expires_at",
    "recall_blocked",
    "blocking_lease_id",
    "possession_subject_id",
    "ended_at",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-lease-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _start(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "lease_id": "lease-1",
        "owner_subject_id": OWNER,
        "lessee_subject_id": LESSEE,
        "asset_refs": ["chair"],
        "lease_scope": "use",
        "status": "lease_open",
        "started_at": 1_000,
        "expires_at": 2_000,
        "recall_blocked": False,
        "possession_subject_id": LESSEE,
    }
    payload.update(overrides)
    return live.start_lease(conn, **payload)


def _end(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "lease_id": "lease-1",
        "ended_at": 1_500,
        "possession_subject_id": OWNER,
        "recall_blocked": True,
    }
    payload.update(overrides)
    return live.end_lease(conn, **payload)


def _row(conn: sqlite3.Connection, lease_id: str = "lease-1") -> tuple:
    found = conn.execute(
        """
        SELECT lease_id, owner_subject_id, lessee_subject_id, asset_refs,
               lease_scope, status, started_at, expires_at, recall_blocked,
               blocking_lease_id, possession_subject_id, ended_at
        FROM live_lease
        WHERE lease_id = ?
        """,
        (lease_id,),
    ).fetchone()
    assert found is not None
    return found


def _loaded(row: tuple) -> tuple:
    return (
        row[0],
        row[1],
        row[2],
        json.loads(row[3]),
        row[4],
        row[5],
        row[6],
        row[7],
        row[8],
        row[9],
        row[10],
        row[11],
    )


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def test_start_gives_possession_to_the_lessee_and_leaves_the_owner() -> None:
    conn = _private()
    started = _start(conn, asset_refs=["chair", "lamp"])
    assert started["kind"] == "lease_started"
    assert started["lease_id"] == "lease-1"
    assert started["owner_subject_id"] == OWNER
    assert started["lessee_subject_id"] == LESSEE
    assert started["asset_refs"] == ("chair", "lamp")
    assert started["lease_scope"] == "use"
    assert started["status"] == "lease_open"
    assert started["started_at"] == 1_000
    assert started["expires_at"] == 2_000
    assert started["event"] == "market.lease_started"
    assert started["recall_blocked"] is False
    assert started["blocking_lease_id"] == ""
    assert started["possession_subject_id"] == LESSEE
    assert started["holds_sol"] is False
    assert started["writes_balance"] is False
    assert started["transfers_ownership"] is False
    assert started["parcel_rent"] is False
    assert _loaded(_row(conn)) == (
        "lease-1",
        OWNER,
        LESSEE,
        ["chair", "lamp"],
        "use",
        "lease_open",
        1_000,
        2_000,
        0,
        "",
        LESSEE,
        None,
    )
    assert _tables(conn) == ["live_lease"]
    columns = [info[1] for info in conn.execute("PRAGMA table_info(live_lease)")]
    assert columns == COLUMNS
    for name in columns:
        for banned in ("lamport", "balance", "fee", "sol"):
            assert banned not in name


def test_a_recall_block_stores_this_lease() -> None:
    conn = _private()
    started = _start(conn, recall_blocked=True)
    assert started["recall_blocked"] is True
    assert started["blocking_lease_id"] == "lease-1"
    assert started["owner_subject_id"] == OWNER
    assert started["possession_subject_id"] == LESSEE
    loaded = _loaded(_row(conn))
    assert loaded[1] == OWNER
    assert loaded[8] == 1
    assert loaded[9] == "lease-1"
    assert loaded[10] == LESSEE
    assert loaded[11] is None
    other = _start(conn, lease_id="lease-2", recall_blocked=False)
    assert other["recall_blocked"] is False
    assert other["blocking_lease_id"] == ""
    assert _loaded(_row(conn, "lease-2"))[8:11] == (0, "", LESSEE)


def test_a_refused_start_writes_nothing() -> None:
    conn = _private()
    try:
        _start(conn, holds_sol=True)
    except lease.TradeLeaseError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("parcel_rent", {"parcel_rent": True}),
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("ownership_stays", {"transfers_ownership": True}),
        (
            "same_party",
            {"lessee_subject_id": OWNER, "possession_subject_id": OWNER},
        ),
        ("asset_missing", {"asset_refs": []}),
        ("status_not_open", {"status": "lease_ended"}),
    )
    for code, overrides in refused:
        try:
            _start(conn, **overrides)
        except lease.TradeLeaseError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_lease").fetchone()[0] == 0


def test_a_second_start_is_a_status_mismatch() -> None:
    conn = _private()
    _start(conn, recall_blocked=True)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _start(conn)
    except lease.TradeLeaseError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _start(conn, holds_sol=True)
    except lease.TradeLeaseError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    loaded = _loaded(_row(conn))
    assert loaded[5] == "lease_open"
    assert loaded[8] == 1
    assert loaded[9] == "lease-1"
    assert loaded[11] is None


def test_end_returns_possession_and_clears_the_recall_block() -> None:
    conn = _private()
    _start(conn, asset_refs=["chair", "lamp"], recall_blocked=True)
    ended = _end(conn, ended_at=1_000)
    assert ended["kind"] == "lease_ended"
    assert ended["lease_id"] == "lease-1"
    assert ended["owner_subject_id"] == OWNER
    assert ended["lessee_subject_id"] == LESSEE
    assert ended["status"] == "lease_ended"
    assert ended["ended_at"] == 1_000
    assert ended["expires_at"] == 2_000
    assert ended["event"] == "market.lease_ended"
    assert ended["possession_subject_id"] == OWNER
    assert ended["recall_blocked"] is False
    assert ended["blocking_lease_id"] == ""
    assert ended["deleted"] is False
    assert ended["holds_sol"] is False
    assert ended["writes_balance"] is False
    assert ended["transfers_ownership"] is False
    assert _loaded(_row(conn)) == (
        "lease-1",
        OWNER,
        LESSEE,
        ["chair", "lamp"],
        "use",
        "lease_ended",
        1_000,
        2_000,
        0,
        "",
        OWNER,
        1_000,
    )
    assert conn.execute("SELECT COUNT(*) FROM live_lease").fetchone()[0] == 1


def test_a_refused_end_leaves_the_open_row() -> None:
    conn = _private()
    _start(conn, recall_blocked=True)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("ownership_stays", {"transfers_ownership": True}),
        ("possession_mismatch", {"possession_subject_id": LESSEE}),
        ("bad_recall", {"recall_blocked": 1}),
    )
    for code, overrides in refused:
        try:
            _end(conn, **overrides)
        except lease.TradeLeaseError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    loaded = _loaded(_row(conn))
    assert loaded[5] == "lease_open"
    assert loaded[8] == 1
    assert loaded[9] == "lease-1"
    assert loaded[10] == LESSEE
    assert loaded[11] is None


def test_a_missing_lease_writes_nothing() -> None:
    conn = _private()
    try:
        _end(conn)
    except lease.TradeLeaseError as exc:
        assert exc.code == "not_open"
    else:
        raise AssertionError("not_open")
    assert _tables(conn) == []

    other = _private()
    try:
        _end(other, holds_sol=True)
    except lease.TradeLeaseError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert _tables(other) == []


def test_a_second_end_leaves_the_ended_row() -> None:
    conn = _private()
    _start(conn, recall_blocked=True)
    _end(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _end(conn, ended_at=1_600)
    except lease.TradeLeaseError as exc:
        assert exc.code == "not_open"
    else:
        raise AssertionError("not_open")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    loaded = _loaded(_row(conn))
    assert loaded[5] == "lease_ended"
    assert loaded[8] == 0
    assert loaded[9] == ""
    assert loaded[10] == OWNER
    assert loaded[11] == 1_500
    assert conn.execute("SELECT COUNT(*) FROM live_lease").fetchone()[0] == 1


def test_two_leases_stay_separate() -> None:
    conn = _private()
    _start(conn)
    second = _start(
        conn,
        lease_id="lease-2",
        asset_refs=["lamp"],
        lease_scope="wear",
        recall_blocked=True,
    )
    assert second["lease_id"] == "lease-2"
    assert second["asset_refs"] == ("lamp",)
    assert second["blocking_lease_id"] == "lease-2"
    ended = _end(conn, lease_id="lease-2")
    assert ended["status"] == "lease_ended"
    assert ended["possession_subject_id"] == OWNER
    assert ended["recall_blocked"] is False
    first = _loaded(_row(conn))
    other = _loaded(_row(conn, "lease-2"))
    assert first[3:6] == (["chair"], "use", "lease_open")
    assert first[8:12] == (0, "", LESSEE, None)
    assert other[3:6] == (["lamp"], "wear", "lease_ended")
    assert other[8:12] == (0, "", OWNER, 1_500)
    assert other[1] == OWNER
    assert other[2] == LESSEE
    assert conn.execute("SELECT COUNT(*) FROM live_lease").fetchone()[0] == 2
