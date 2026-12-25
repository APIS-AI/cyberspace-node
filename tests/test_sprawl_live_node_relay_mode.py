"""A node relay mode is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_node_relay_mode as live  # noqa: E402
import sprawl_node_relay_mode as mode_check  # noqa: E402


COLUMNS = [
    "mode",
    "accepts_direct",
    "accepts_relayed",
    "prefer_relay",
    "readable",
]

DIRECT = ("direct_allowed", 1, 1, 0, 1)
PREFERRED = ("relay_preferred", 1, 1, 1, 1)
ONLY = ("relay_only", 0, 1, 1, 1)

_FIELDS = {
    "mode": "direct_allowed",
    "node_id": "node-mode-secret",
    "ingress": None,
    "forwarding_metadata": None,
    "accepts_direct": None,
    "accepts_relayed": None,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-node-relay-mode-")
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
    fields = dict(_FIELDS)
    fields.update(overrides)
    return live.store_node_relay_mode(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT mode, accepts_direct, accepts_relayed, prefer_relay, readable
            FROM live_node_relay_mode
            ORDER BY mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except mode_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], mode: str = "direct_allowed") -> None:
    table = {
        "direct_allowed": (True, True, False),
        "relay_preferred": (True, True, True),
        "relay_only": (False, True, True),
    }
    accepts_direct, accepts_relayed, prefer_relay = table[mode]
    assert result == {
        "kind": "node_relay_mode",
        "readable": True,
        "stored": False,
        "mode": mode,
        "accepts_direct": accepts_direct,
        "accepts_relayed": accepts_relayed,
        "prefer_relay": prefer_relay,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    rendered = repr(result)
    assert "node-mode-secret" not in rendered
    assert "node-mode-again" not in rendered
    assert "node_id" not in result
    assert "ingress" not in result
    assert "forwarding_metadata" not in result


def _stays_off(dumped: str) -> None:
    assert "node-mode-secret" not in dumped
    assert "node-mode-again" not in dumped
    assert "leaked-node" not in dumped
    assert "leaked-ingress" not in dumped
    assert "node_id" not in dumped
    assert "ingress" not in dumped
    assert "forwarding_metadata" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_relay_transport" not in dumped
    assert "participant_positions" not in dumped


def test_a_mode_records_the_policy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_node_relay_mode"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_node_relay_mode)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "node" not in lowered
        assert "ingress" not in lowered
        assert "metadata" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, node_id="node-mode-again", ingress="direct")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    preferred = _store(
        conn,
        mode="relay_preferred",
        node_id="node-mode-again",
        ingress="direct",
    )
    _quiet(preferred, mode="relay_preferred")
    before = _dump(conn)
    changes = conn.total_changes
    preferred_again = _store(
        conn,
        mode="relay_preferred",
        node_id="node-mode-secret",
        accepts_direct=True,
        accepts_relayed=True,
    )
    _quiet(preferred_again, mode="relay_preferred")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    only = _store(
        conn,
        mode="relay_only",
        ingress="relayed",
        forwarding_metadata=True,
    )
    _quiet(only, mode="relay_only")
    before = _dump(conn)
    changes = conn.total_changes
    only_again = _store(conn, mode="relay_only", node_id="node-mode-again")
    _quiet(only_again, mode="relay_only")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_mode", mode="open")
    _refuses(conn, "bad_mode", mode="")
    _refuses(conn, "bad_mode", mode=None)
    _refuses(conn, "field_missing", node_id="")
    _refuses(conn, "field_missing", node_id=None)
    _refuses(conn, "dishonest_mode", accepts_direct=False)
    _refuses(conn, "dishonest_mode", mode="relay_preferred", accepts_relayed=False)
    _refuses(conn, "dishonest_mode", mode="relay_only", accepts_direct=True)
    _refuses(conn, "direct_rejected", mode="relay_only", ingress="direct")
    _refuses(
        conn,
        "direct_rejected",
        mode="relay_only",
        ingress="direct",
        forwarding_metadata=True,
    )
    _refuses(conn, "metadata_missing", mode="relay_only", ingress="relayed")
    _refuses(
        conn,
        "metadata_missing",
        mode="relay_only",
        ingress="relayed",
        forwarding_metadata=False,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [DIRECT, ONLY, PREFERRED]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "direct_allowed" in dumped
    assert "relay_preferred" in dumped
    assert "relay_only" in dumped
    assert "live_node_relay_mode" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_mode", {"mode": "open"}),
        ("bad_mode", {"mode": ""}),
        ("bad_mode", {"mode": None}),
        ("field_missing", {"node_id": ""}),
        ("field_missing", {"node_id": None}),
        ("dishonest_mode", {"accepts_direct": False}),
        ("dishonest_mode", {"mode": "relay_only", "accepts_direct": True}),
        ("direct_rejected", {"mode": "relay_only", "ingress": "direct"}),
        ("metadata_missing", {"mode": "relay_only", "ingress": "relayed"}),
        (
            "metadata_missing",
            {
                "mode": "relay_only",
                "ingress": "relayed",
                "forwarding_metadata": False,
            },
        ),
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
    _refuses(conn, "field_missing", node_id="")
    _refuses(conn, "direct_rejected", mode="relay_only", ingress="direct")
    _refuses(conn, "holds_sol", mode="relay_preferred", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_node_relay_mode").fetchone()[0]
    assert count == 0
    assert "node-mode-secret" not in before


def test_a_result_that_is_not_a_mode_writes_nothing() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "mode"
        return result

    live.check_node_relay_mode = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_node_relay_mode = original
    assert created["kind"] == "mode"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_node_relay_mode = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_relay_mode = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_node_relay_mode = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_relay_mode = original
    assert _tables(conn) == []


def test_a_missing_mode_is_history_rewrite() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["mode"]
        return result

    live.check_node_relay_mode = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_relay_mode = original
    assert _tables(conn) == []


def test_an_unknown_mode_is_history_rewrite() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def unknown(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["mode"] = "open"
        return result

    live.check_node_relay_mode = unknown
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_relay_mode = original
    assert _tables(conn) == []


def test_a_direct_bit_that_does_not_match_is_history_rewrite() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def flipped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepts_direct"] = False
        return result

    live.check_node_relay_mode = flipped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_relay_mode = original
    assert _tables(conn) == []


def test_a_relayed_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def closed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepts_relayed"] = False
        return result

    live.check_node_relay_mode = closed
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_relay_mode = original
    assert _tables(conn) == []


def test_a_prefer_bit_that_does_not_match_is_history_rewrite() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def preferred(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["prefer_relay"] = True
        return result

    live.check_node_relay_mode = preferred
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_relay_mode = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["accepts_direct"] = "yes"
        return result

    live.check_node_relay_mode = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_relay_mode = original
    assert created["accepts_direct"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_node_relay_mode = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_relay_mode = original
    assert _tables(conn) == []


def test_a_different_direct_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_relay_mode (
            mode, accepts_direct, accepts_relayed, prefer_relay, readable
        ) VALUES ('direct_allowed', 0, 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("direct_allowed", 0, 1, 0, 1)]


def test_a_different_relayed_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_relay_mode (
            mode, accepts_direct, accepts_relayed, prefer_relay, readable
        ) VALUES ('relay_preferred', 1, 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", mode="relay_preferred")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("relay_preferred", 1, 0, 1, 1)]


def test_a_different_prefer_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_relay_mode (
            mode, accepts_direct, accepts_relayed, prefer_relay, readable
        ) VALUES ('direct_allowed', 1, 1, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("direct_allowed", 1, 1, 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_relay_mode (
            mode, accepts_direct, accepts_relayed, prefer_relay, readable
        ) VALUES ('relay_only', 0, 1, 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        mode="relay_only",
        ingress="relayed",
        forwarding_metadata=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("relay_only", 0, 1, 1, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_node_relay_mode
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["node_id"] = "leaked-node"
        result["ingress"] = "leaked-ingress"
        result["forwarding_metadata"] = True
        return result

    live.check_node_relay_mode = leaked
    try:
        created = _store(conn)
    finally:
        live.check_node_relay_mode = original
    assert created["kind"] == "node_relay_mode"
    assert _rows(conn) == [DIRECT]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_node_relay_mode SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_node_relay_mode")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [DIRECT]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_relay_mode(conn, "direct_allowed")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
