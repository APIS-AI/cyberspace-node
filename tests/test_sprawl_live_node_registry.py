"""A node-registry claim is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_node_registry as live  # noqa: E402
import sprawl_node_registry as registry_check  # noqa: E402


COLUMNS = [
    "kind",
    "registered",
    "readable",
]

CLAIM = ("node_registry", 0, 1)

_FIELDS = {
    "node_id": "node-registry-secret",
    "endpoint": "wss://endpoint-registry-secret",
    "capabilities": ["cap-registry-secret"],
    "reachable": True,
    "metadata": {"note": "meta-registry-secret"},
    "relay_role": "relay-registry-secret",
    "tracks_private_internals": False,
    "tracks_room_transcript": False,
    "tracks_local_tool_behavior": False,
    "includes_private_key": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-node-registry-")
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
    return live.store_node_registry(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT kind, registered, readable
            FROM live_node_registry
            ORDER BY kind
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except registry_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], node_id: str, endpoint: str) -> None:
    assert result == {
        "kind": "node_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "node_id": node_id,
        "endpoint": endpoint,
    }
    assert "capabilities" not in result
    assert "reachable" not in result
    assert "metadata" not in result
    assert "relay_role" not in result
    rendered = repr(result)
    assert "cap-registry-secret" not in rendered
    assert "meta-registry-secret" not in rendered
    assert "relay-registry-secret" not in rendered
    assert "cap-registry-again" not in rendered
    assert "meta-registry-again" not in rendered
    assert "relay-registry-again" not in rendered
    assert "private-registry-secret" not in rendered
    assert "transcript-registry-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "node-registry-secret" not in dumped
    assert "endpoint-registry-secret" not in dumped
    assert "cap-registry-secret" not in dumped
    assert "meta-registry-secret" not in dumped
    assert "relay-registry-secret" not in dumped
    assert "node-registry-again" not in dumped
    assert "endpoint-registry-again" not in dumped
    assert "cap-registry-again" not in dumped
    assert "meta-registry-again" not in dumped
    assert "relay-registry-again" not in dumped
    assert "private-registry-secret" not in dumped
    assert "transcript-registry-secret" not in dumped
    assert "tool-registry-secret" not in dumped
    assert "node_id" not in dumped
    assert "endpoint" not in dumped
    assert "capabilities" not in dumped
    assert "reachable" not in dumped
    assert "metadata" not in dumped
    assert "relay_role" not in dumped
    assert "lamport" not in dumped
    assert "balance" not in dumped
    assert "live_signed_flow_fields" not in dumped
    assert "participant_positions" not in dumped


def test_a_claim_records_the_policy_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created, "node-registry-secret", "wss://endpoint-registry-secret")
    assert _tables(conn) == ["live_node_registry"]
    names = [
        row[1]
        for row in conn.execute("PRAGMA table_info(live_node_registry)")
    ]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "node_id" not in lowered
        assert "endpoint" not in lowered
        assert "capab" not in lowered
        assert "reachable" not in lowered
        assert "metadata" not in lowered
        assert "relay" not in lowered
        assert "private" not in lowered
        assert "transcript" not in lowered
        assert "lamport" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
        assert "balance" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        node_id="node-registry-again",
        endpoint="wss://endpoint-registry-again",
        capabilities=["cap-registry-again"],
        reachable=False,
        metadata={"note": "meta-registry-again"},
        relay_role="relay-registry-again",
    )
    _quiet(again, "node-registry-again", "wss://endpoint-registry-again")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_node", node_id="")
    _refuses(conn, "bad_node", node_id="   ")
    _refuses(conn, "bad_node", node_id=None)
    _refuses(conn, "bad_endpoint", endpoint="")
    _refuses(conn, "bad_endpoint", endpoint="   ")
    _refuses(conn, "bad_endpoint", endpoint=5)
    _refuses(conn, "bad_capabilities", capabilities="cap-registry-secret")
    _refuses(conn, "bad_capabilities", capabilities=None)
    _refuses(conn, "bad_reachable", reachable="yes")
    _refuses(conn, "bad_reachable", reachable=1)
    _refuses(conn, "bad_metadata", metadata=[])
    _refuses(conn, "bad_metadata", metadata=None)
    _refuses(conn, "bad_relay_role", relay_role="")
    _refuses(conn, "bad_relay_role", relay_role="   ")
    _refuses(conn, "bad_relay_role", relay_role=1)
    _refuses(conn, "private_internals", tracks_private_internals=True)
    _refuses(conn, "room_transcript", tracks_room_transcript=True)
    _refuses(conn, "local_tool", tracks_local_tool_behavior=True)
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "dishonest_claim", holds_sol=None)
    _refuses(conn, "dishonest_claim", writes_balance=0)
    _refuses(conn, "dishonest_claim", routes_sol="no")
    _refuses(conn, "dishonest_claim", tracks_private_internals=0)
    _refuses(conn, "dishonest_claim", tracks_room_transcript="no")
    _refuses(conn, "dishonest_claim", tracks_local_tool_behavior=None)
    _refuses(conn, "dishonest_claim", includes_private_key=1)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CLAIM]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_node_registry" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_node", {"node_id": ""}),
        ("bad_node", {"node_id": "   "}),
        ("bad_node", {"node_id": None}),
        ("bad_endpoint", {"endpoint": ""}),
        ("bad_endpoint", {"endpoint": "   "}),
        ("bad_endpoint", {"endpoint": 5}),
        ("bad_capabilities", {"capabilities": "cap-registry-secret"}),
        ("bad_capabilities", {"capabilities": None}),
        ("bad_reachable", {"reachable": "yes"}),
        ("bad_reachable", {"reachable": 1}),
        ("bad_metadata", {"metadata": []}),
        ("bad_metadata", {"metadata": None}),
        ("bad_relay_role", {"relay_role": ""}),
        ("bad_relay_role", {"relay_role": "   "}),
        ("bad_relay_role", {"relay_role": 1}),
        ("private_internals", {"tracks_private_internals": True}),
        ("room_transcript", {"tracks_room_transcript": True}),
        ("local_tool", {"tracks_local_tool_behavior": True}),
        ("private_key", {"includes_private_key": True}),
        ("dishonest_claim", {"holds_sol": None}),
        ("dishonest_claim", {"writes_balance": 0}),
        ("dishonest_claim", {"routes_sol": "no"}),
        ("dishonest_claim", {"tracks_private_internals": 0}),
        ("dishonest_claim", {"tracks_room_transcript": "no"}),
        ("dishonest_claim", {"tracks_local_tool_behavior": None}),
        ("dishonest_claim", {"includes_private_key": 1}),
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
    _refuses(conn, "bad_node", node_id="")
    _refuses(conn, "bad_endpoint", endpoint="")
    _refuses(conn, "private_key", includes_private_key=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute(
        "SELECT COUNT(*) FROM live_node_registry"
    ).fetchone()[0]
    assert count == 0
    assert "node-registry-secret" not in before
    assert "endpoint-registry-secret" not in before


def test_a_result_that_is_not_registry_writes_nothing() -> None:
    original = live.check_node_registry
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "registry"
        return result

    live.check_node_registry = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_node_registry = original
    assert created["kind"] == "registry"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_node_registry
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_node_registry = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_registry = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_node_registry
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_node_registry = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_registry = original
    assert _tables(conn) == []


def test_a_missing_registered_bit_writes_nothing() -> None:
    original = live.check_node_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["registered"]
        return result

    live.check_node_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_registry = original
    assert "registered" not in created
    assert _tables(conn) == []


def test_a_registered_bit_that_is_not_false_is_history_rewrite() -> None:
    original = live.check_node_registry
    conn = _private()

    def registered(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = True
        return result

    live.check_node_registry = registered
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_registry = original
    assert _tables(conn) == []


def test_a_registered_bit_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_node_registry
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["registered"] = "yes"
        return result

    live.check_node_registry = noisy
    try:
        created = _store(conn)
    finally:
        live.check_node_registry = original
    assert created["registered"] == "yes"
    assert _tables(conn) == []


def test_a_missing_readable_bit_writes_nothing() -> None:
    original = live.check_node_registry
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["readable"]
        return result

    live.check_node_registry = missing
    try:
        created = _store(conn)
    finally:
        live.check_node_registry = original
    assert "readable" not in created
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_node_registry
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_node_registry = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_node_registry = original
    assert _tables(conn) == []


def test_a_different_registered_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_registry (
            kind, registered, readable
        ) VALUES ('node_registry', 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("node_registry", 1, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_node_registry (
            kind, registered, readable
        ) VALUES ('node_registry', 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("node_registry", 0, 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_node_registry
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["capabilities"] = ["cap-registry-secret"]
        result["metadata"] = {"note": "meta-registry-secret"}
        result["relay_role"] = "relay-registry-secret"
        result["private_key"] = "private-registry-secret"
        result["transcript"] = "transcript-registry-secret"
        result["tool"] = "tool-registry-secret"
        return result

    live.check_node_registry = leaked
    try:
        created = _store(conn)
    finally:
        live.check_node_registry = original
    assert created["kind"] == "node_registry"
    assert created["capabilities"] == ["cap-registry-secret"]
    assert created["registered"] is False
    assert _rows(conn) == [CLAIM]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_node_registry SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_node_registry")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [CLAIM]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_node_registry(conn, "node-registry-secret")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
