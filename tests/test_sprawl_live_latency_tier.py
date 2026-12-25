"""A latency tier is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_ghost_boundary as boundary  # noqa: E402
import sprawl_live_latency_tier as live  # noqa: E402


COLUMNS = [
    "tier",
    "ghosting_assumed",
    "readable",
]

NEAR = ("near_live", 0, 1)
NEAR_GHOST = ("near_live", 1, 1)
LONG = ("long_latency", 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-latency-tier-")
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
        "tier": "near_live",
        "ghosting_assumed": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "latency_market": False,
    }
    body.update(overrides)
    return live.store_latency_tier(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT tier, ghosting_assumed, readable
            FROM live_latency_tier
            ORDER BY tier, ghosting_assumed
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except boundary.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    *,
    tier: str = "near_live",
    ghosting: bool = False,
) -> None:
    assert result["kind"] == "latency_tier"
    assert result["tier"] == tier
    assert result["ghosting_assumed"] is ghosting
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "latency_market" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "market" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_relay_carry" not in dumped
    assert "participant_positions" not in dumped


def test_a_tier_records_the_name_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_latency_tier"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_latency_tier)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "market" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, latency_market=False)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    ghosted = _store(conn, ghosting_assumed=True)
    _quiet(ghosted, ghosting=True)
    distant = _store(conn, tier="long_latency", ghosting_assumed=True)
    _quiet(distant, tier="long_latency", ghosting=True)
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(conn, tier="long_latency", ghosting_assumed=True)
    _quiet(repeated, tier="long_latency", ghosting=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_tier", tier="live")
    _refuses(conn, "bad_tier", tier="")
    _refuses(conn, "bad_tier", tier=None)
    _refuses(conn, "ghosting_required", tier="long_latency", ghosting_assumed=False)
    _refuses(conn, "ghosting_required", tier="near_live", ghosting_assumed=None)
    _refuses(conn, "latency_market", latency_market=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [LONG, NEAR, NEAR_GHOST]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_latency_tier" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_tier", {"tier": "live"}),
        ("bad_tier", {"tier": ""}),
        ("bad_tier", {"tier": None}),
        ("ghosting_required", {"tier": "long_latency", "ghosting_assumed": False}),
        ("ghosting_required", {"ghosting_assumed": None}),
        ("latency_market", {"latency_market": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "latency_market", latency_market=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_latency_tier").fetchone()[0] == 0


def test_a_result_that_is_not_a_tier_writes_nothing() -> None:
    original = live.check_latency_tier
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "relay_carry"
        return result

    live.check_latency_tier = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_latency_tier = original
    assert created["kind"] == "relay_carry"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_latency_tier
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_latency_tier = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_latency_tier = original
    assert _tables(conn) == []


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_latency_tier (
            tier, ghosting_assumed, readable
        ) VALUES ('near_live', 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("near_live", 0, 0)]


def test_a_leaked_market_flag_stays_off_the_row() -> None:
    original = live.check_latency_tier
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["latency_market"] = True
        return result

    live.check_latency_tier = leaked
    try:
        created = _store(conn)
    finally:
        live.check_latency_tier = original
    assert created["kind"] == "latency_tier"
    assert created["tier"] == "near_live"
    assert _rows(conn) == [NEAR]
    assert "market" not in _dump(conn)


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "bad_tier", tier="live")
    assert "live_latency_tier" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [NEAR]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_latency_tier SET readable = 0",
        "DELETE FROM live_latency_tier",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_latency_tier_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_latency_tier(conn, "near_live")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("tier")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_latency_tier.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "market" not in schema
    assert "lamport" not in schema
    assert "balance" not in schema
    assert "signature" not in schema
    assert "fee" not in schema


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, ghosting_assumed=False)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [NEAR]
