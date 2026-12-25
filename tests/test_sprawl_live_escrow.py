from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_escrow as live
import sprawl_trade_escrow as escrow


OWNER = "owner-1"
AGENT = "agent-1"
COLUMNS = [
    "escrow_id",
    "sale_id",
    "owner_subject_id",
    "escrow_agent_subject_id",
    "asset_refs",
    "payment_ref",
    "status",
    "custody_subject_id",
    "custody_history",
    "opened_at",
    "expires_at",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-escrow-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _open(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "escrow_id": "escrow-1",
        "sale_id": "sale-1",
        "owner_subject_id": OWNER,
        "escrow_agent_subject_id": AGENT,
        "asset_refs": ["chair"],
        "payment_ref": "",
        "from_status": "escrow_offered",
        "to_status": "escrow_opened",
        "custody_subject_id": AGENT,
        "opened_at": 1_000,
        "expires_at": 2_000,
    }
    payload.update(overrides)
    return live.store_escrow(conn, **payload)


def _step(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "escrow_id": "escrow-1",
        "sale_id": "sale-1",
        "owner_subject_id": OWNER,
        "escrow_agent_subject_id": AGENT,
        "asset_refs": ["chair"],
        "payment_ref": "",
        "from_status": "escrow_opened",
        "to_status": "escrow_funded",
        "custody_subject_id": AGENT,
        "opened_at": 1_000,
        "expires_at": 2_000,
    }
    payload.update(overrides)
    return live.store_escrow(conn, **payload)


def _row(conn: sqlite3.Connection, escrow_id: str = "escrow-1") -> tuple:
    found = conn.execute(
        """
        SELECT escrow_id, sale_id, owner_subject_id, escrow_agent_subject_id,
               asset_refs, payment_ref, status, custody_subject_id,
               custody_history, opened_at, expires_at
        FROM live_escrow
        WHERE escrow_id = ?
        """,
        (escrow_id,),
    ).fetchone()
    assert found is not None
    return found


def _loaded(row: tuple) -> tuple:
    return (
        row[0],
        row[1],
        row[2],
        row[3],
        json.loads(row[4]),
        row[5],
        row[6],
        row[7],
        json.loads(row[8]),
        row[9],
        row[10],
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _step(conn, **overrides)
    except escrow.TradeEscrowError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_open_stores_custody_and_leaves_the_owner() -> None:
    conn = _private()
    opened = _open(conn)
    assert opened["kind"] == "escrow_transition"
    assert opened["escrow_id"] == "escrow-1"
    assert opened["sale_id"] == "sale-1"
    assert opened["owner_subject_id"] == OWNER
    assert opened["escrow_agent_subject_id"] == AGENT
    assert opened["asset_refs"] == ("chair",)
    assert opened["payment_ref"] == ""
    assert opened["from_status"] == "escrow_offered"
    assert opened["status"] == "escrow_opened"
    assert opened["custody_subject_id"] == AGENT
    assert opened["custody_history"] == [OWNER, AGENT]
    assert opened["opened_at"] == 1_000
    assert opened["expires_at"] == 2_000
    assert opened["event"] == "market.escrow_opened"
    assert opened["funded"] is False
    assert opened["holds_sol"] is False
    assert opened["writes_balance"] is False
    assert opened["transfers_ownership"] is False
    assert _loaded(_row(conn)) == (
        "escrow-1",
        "sale-1",
        OWNER,
        AGENT,
        ["chair"],
        "",
        "escrow_opened",
        AGENT,
        [OWNER, AGENT],
        1_000,
        2_000,
    )
    tables = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]
    assert tables == ["live_escrow"]
    columns = [info[1] for info in conn.execute("PRAGMA table_info(live_escrow)")]
    assert columns == COLUMNS
    for name in columns:
        for banned in ("lamport", "balance", "fee", "funded", "sol"):
            assert banned not in name


def test_a_refused_open_writes_nothing() -> None:
    conn = _private()
    try:
        _open(conn, holds_sol=True)
    except escrow.TradeEscrowError as exc:
        assert exc.code == "escrow_holds_sol"
    else:
        raise AssertionError("escrow_holds_sol")
    names = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    ]
    assert names == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("escrow_holds_sol", {"holds_sol": True}),
        ("escrow_holds_sol", {"sol_in_escrow": 1}),
        ("server_balance", {"writes_balance": True}),
        ("ownership_stays", {"transfers_ownership": True}),
        ("provenance_rewritten", {"rewrites_history": True}),
        (
            "same_party",
            {"escrow_agent_subject_id": OWNER, "custody_subject_id": OWNER},
        ),
        ("payment_stays_empty", {"payment_ref": "pay-1"}),
    )
    for code, overrides in refused:
        try:
            _open(conn, **overrides)
        except escrow.TradeEscrowError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_escrow").fetchone()[0] == 0


def test_fund_appends_custody_and_stores_the_payment_ref() -> None:
    conn = _private()
    _open(conn)
    funded = _step(conn, payment_ref="pay-ref-1")
    assert funded["status"] == "escrow_funded"
    assert funded["from_status"] == "escrow_opened"
    assert funded["event"] == "market.escrow_opened"
    assert funded["funded"] is True
    assert funded["payment_ref"] == "pay-ref-1"
    assert funded["custody_subject_id"] == AGENT
    assert funded["custody_history"] == [OWNER, AGENT, AGENT]
    assert funded["owner_subject_id"] == OWNER
    assert funded["holds_sol"] is False
    assert funded["writes_balance"] is False
    assert funded["transfers_ownership"] is False
    loaded = _loaded(_row(conn))
    assert loaded[2] == OWNER
    assert loaded[5] == "pay-ref-1"
    assert loaded[6] == "escrow_funded"
    assert loaded[7] == AGENT
    assert loaded[8] == [OWNER, AGENT, AGENT]
    columns = [info[1] for info in conn.execute("PRAGMA table_info(live_escrow)")]
    assert "funded" not in columns


def test_release_appends_the_owner_and_keeps_earlier_custody() -> None:
    conn = _private()
    _open(conn)
    _step(conn, payment_ref="pay-ref-1")
    released = _step(
        conn,
        from_status="escrow_funded",
        to_status="escrow_released",
        custody_subject_id=OWNER,
        payment_ref="pay-ref-1",
    )
    assert released["status"] == "escrow_released"
    assert released["event"] == "market.escrow_released"
    assert released["funded"] is False
    assert released["owner_subject_id"] == OWNER
    assert released["custody_subject_id"] == OWNER
    assert released["custody_history"] == [OWNER, AGENT, AGENT, OWNER]
    assert released["payment_ref"] == "pay-ref-1"
    assert released["transfers_ownership"] is False
    assert released["holds_sol"] is False
    loaded = _loaded(_row(conn))
    assert loaded[2] == OWNER
    assert loaded[3] == AGENT
    assert loaded[5] == "pay-ref-1"
    assert loaded[6] == "escrow_released"
    assert loaded[7] == OWNER
    assert loaded[8] == [OWNER, AGENT, AGENT, OWNER]
    assert loaded[8][:3] == [OWNER, AGENT, AGENT]
    assert conn.execute("SELECT COUNT(*) FROM live_escrow").fetchone()[0] == 1


def test_a_skipped_step_leaves_the_opened_row() -> None:
    conn = _private()
    _open(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "bad_transition",
        from_status="escrow_opened",
        to_status="escrow_released",
        custody_subject_id=OWNER,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    loaded = _loaded(_row(conn))
    assert loaded[6] == "escrow_opened"
    assert loaded[8] == [OWNER, AGENT]


def test_a_missing_escrow_writes_nothing() -> None:
    conn = _private()
    try:
        _step(conn, payment_ref="pay-ref-1")
    except escrow.TradeEscrowError as exc:
        assert exc.code == "escrow_missing"
    else:
        raise AssertionError("escrow_missing")
    names = [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    ]
    assert names == []


def test_a_second_open_is_a_status_mismatch() -> None:
    conn = _private()
    _open(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _open(conn)
    except escrow.TradeEscrowError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _loaded(_row(conn))[6] == "escrow_opened"


def test_a_stale_from_status_is_not_the_check_error() -> None:
    conn = _private()
    _open(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _step(
            conn,
            from_status="escrow_released",
            to_status="escrow_opened",
            custody_subject_id=AGENT,
        )
    except escrow.TradeEscrowError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    loaded = _loaded(_row(conn))
    assert loaded[6] == "escrow_opened"
    assert loaded[8] == [OWNER, AGENT]


def test_a_different_party_is_an_escrow_mismatch() -> None:
    conn = _private()
    _open(conn)
    before = _dump(conn)
    changes = conn.total_changes
    cases = (
        {"owner_subject_id": "owner-2", "payment_ref": "pay-ref-1"},
        {"sale_id": "sale-2", "payment_ref": "pay-ref-1"},
        {"asset_refs": ["table"], "payment_ref": "pay-ref-1"},
        {"opened_at": 1_001, "payment_ref": "pay-ref-1"},
        {
            "escrow_agent_subject_id": "agent-2",
            "custody_subject_id": AGENT,
            "payment_ref": "pay-ref-1",
        },
    )
    for overrides in cases:
        _refuses(conn, "escrow_mismatch", **overrides)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    loaded = _loaded(_row(conn))
    assert loaded[1] == "sale-1"
    assert loaded[2] == OWNER
    assert loaded[3] == AGENT
    assert loaded[4] == ["chair"]
    assert loaded[6] == "escrow_opened"
    assert loaded[8] == [OWNER, AGENT]
    assert loaded[9] == 1_000
    assert loaded[10] == 2_000


def test_dispute_keeps_the_agent_and_close_returns_the_owner() -> None:
    conn = _private()
    _open(conn)
    _step(conn, payment_ref="pay-ref-1")
    _open(conn, escrow_id="escrow-expire")
    _open(conn, escrow_id="escrow-default")
    disputed = _step(
        conn,
        from_status="escrow_funded",
        to_status="escrow_disputed",
        custody_subject_id=AGENT,
        payment_ref="pay-ref-1",
    )
    assert disputed["status"] == "escrow_disputed"
    assert disputed["event"] == "market.escrow_disputed"
    assert disputed["custody_subject_id"] == AGENT
    assert disputed["custody_history"] == [OWNER, AGENT, AGENT, AGENT]
    assert disputed["funded"] is False
    expired = _step(
        conn,
        escrow_id="escrow-expire",
        from_status="escrow_opened",
        to_status="escrow_expired",
        custody_subject_id=OWNER,
    )
    assert expired["status"] == "escrow_expired"
    assert expired["event"] == "market.escrow_expired"
    assert expired["custody_history"] == [OWNER, AGENT, OWNER]
    defaulted = _step(
        conn,
        escrow_id="escrow-default",
        from_status="escrow_opened",
        to_status="escrow_defaulted",
        custody_subject_id=OWNER,
    )
    assert defaulted["status"] == "escrow_defaulted"
    assert defaulted["event"] == "market.escrow_defaulted"
    assert defaulted["custody_history"] == [OWNER, AGENT, OWNER]
    assert _loaded(_row(conn))[6:] == (
        "escrow_disputed",
        AGENT,
        [OWNER, AGENT, AGENT, AGENT],
        1_000,
        2_000,
    )
    assert _loaded(_row(conn, "escrow-expire"))[6:9] == (
        "escrow_expired",
        OWNER,
        [OWNER, AGENT, OWNER],
    )
    assert _loaded(_row(conn, "escrow-default"))[6:9] == (
        "escrow_defaulted",
        OWNER,
        [OWNER, AGENT, OWNER],
    )
    assert _loaded(_row(conn))[2] == OWNER
    assert _loaded(_row(conn, "escrow-expire"))[2] == OWNER
    assert _loaded(_row(conn, "escrow-default"))[2] == OWNER


def test_two_escrows_stay_separate() -> None:
    conn = _private()
    _open(conn)
    second = _open(conn, escrow_id="escrow-2", asset_refs=["lamp"])
    assert second["escrow_id"] == "escrow-2"
    assert second["asset_refs"] == ("lamp",)
    funded = _step(
        conn,
        escrow_id="escrow-2",
        asset_refs=["lamp"],
        payment_ref="pay-ref-2",
    )
    assert funded["custody_history"] == [OWNER, AGENT, AGENT]
    first = _loaded(_row(conn))
    other = _loaded(_row(conn, "escrow-2"))
    assert first[4] == ["chair"]
    assert first[5] == ""
    assert first[6] == "escrow_opened"
    assert first[8] == [OWNER, AGENT]
    assert other[4] == ["lamp"]
    assert other[5] == "pay-ref-2"
    assert other[6] == "escrow_funded"
    assert other[8] == [OWNER, AGENT, AGENT]
    assert conn.execute("SELECT COUNT(*) FROM live_escrow").fetchone()[0] == 2


def test_a_refused_fund_leaves_the_opened_row() -> None:
    conn = _private()
    _open(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("escrow_holds_sol", {"holds_sol": True, "payment_ref": "pay-ref-1"}),
        ("escrow_holds_sol", {"sol_in_escrow": 1, "payment_ref": "pay-ref-1"}),
        ("server_balance", {"writes_balance": True, "payment_ref": "pay-ref-1"}),
        (
            "ownership_stays",
            {"transfers_ownership": True, "payment_ref": "pay-ref-1"},
        ),
        (
            "provenance_rewritten",
            {"rewrites_history": True, "payment_ref": "pay-ref-1"},
        ),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    loaded = _loaded(_row(conn))
    assert loaded[5] == ""
    assert loaded[6] == "escrow_opened"
    assert loaded[8] == [OWNER, AGENT]
