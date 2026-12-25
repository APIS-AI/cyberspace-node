"""A relay session is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_relay_session as live  # noqa: E402
import sprawl_relay_session as session  # noqa: E402


COLUMNS = [
    "relay_session_id",
    "client_mode",
    "relay_id",
    "destination_node_id",
    "readable",
]

DIRECT = ("sess-1", "direct", "relay-1", "node-1", 1)
HOP = ("sess-1", "single_hop", "relay-1", "node-1", 1)
BLIND = ("sess-1", "blind_single_hop", "relay-1", "node-1", 1)
OTHER = ("sess-2", "direct", "relay-1", "node-1", 1)

_URL = "https://node-session-secret.example/sprawl"
_URL_AGAIN = "https://node-session-again.example/sprawl"
_IDENTITY = "identity-session-secret"

_FIELDS = {
    "relay_session_id": "sess-1",
    "relay_id": "relay-1",
    "destination_node_id": "node-1",
    "destination_node_url": _URL,
    "client_mode": "direct",
    "status": "status-session-secret",
    "lease_started_at": "started-session-secret",
    "lease_expires_at": "expires-session-secret",
    "last_activity_at": "activity-session-secret",
    "identity_id": None,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-relay-session-")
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
    return live.store_relay_session(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT relay_session_id, client_mode, relay_id,
                   destination_node_id, readable
            FROM live_relay_session
            ORDER BY relay_session_id, client_mode
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except session.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    mode: str = "direct",
    session_id: str = "sess-1",
    relay_id: str = "relay-1",
    destination: str = "node-1",
) -> None:
    assert result == {
        "kind": "relay_session",
        "readable": True,
        "stored": False,
        "relay_session_id": session_id,
        "relay_id": relay_id,
        "destination_node_id": destination,
        "client_mode": mode,
    }
    rendered = repr(result)
    assert _URL not in rendered
    assert _URL_AGAIN not in rendered
    assert "status-session-secret" not in rendered
    assert "status-session-again" not in rendered
    assert "started-session-secret" not in rendered
    assert "started-session-again" not in rendered
    assert "expires-session-secret" not in rendered
    assert "expires-session-again" not in rendered
    assert "activity-session-secret" not in rendered
    assert "activity-session-again" not in rendered
    assert _IDENTITY not in rendered
    assert "identity-session-again" not in rendered
    assert "destination_node_url" not in result
    assert "identity_id" not in result
    assert "status" not in result
    assert "lease_started_at" not in result
    assert "lease_expires_at" not in result
    assert "last_activity_at" not in result


def _stays_off(dumped: str) -> None:
    assert _URL not in dumped
    assert _URL_AGAIN not in dumped
    assert "status-session-secret" not in dumped
    assert "status-session-again" not in dumped
    assert "started-session-secret" not in dumped
    assert "started-session-again" not in dumped
    assert "expires-session-secret" not in dumped
    assert "expires-session-again" not in dumped
    assert "activity-session-secret" not in dumped
    assert "activity-session-again" not in dumped
    assert _IDENTITY not in dumped
    assert "identity-session-again" not in dumped
    assert "leaked-url" not in dumped
    assert "leaked-status" not in dumped
    assert "leaked-lease" not in dumped
    assert "destination_node_url" not in dumped
    assert "lease_started_at" not in dumped
    assert "lease_expires_at" not in dumped
    assert "last_activity_at" not in dumped
    assert "identity_id" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_relay_service" not in dumped
    assert "participant_positions" not in dumped


def test_a_session_records_the_ids_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn, identity_id=_IDENTITY)
    _quiet(created)
    assert _tables(conn) == ["live_relay_session"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_relay_session)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "url" not in lowered
        assert "status" not in lowered
        assert "lease" not in lowered
        assert "activity" not in lowered
        assert "identity" not in lowered
        assert "time" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        destination_node_url=_URL_AGAIN,
        status="status-session-again",
        lease_started_at="started-session-again",
        lease_expires_at="expires-session-again",
        last_activity_at="activity-session-again",
        identity_id="identity-session-again",
    )
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    hop = _store(conn, client_mode="single_hop", identity_id=_IDENTITY)
    _quiet(hop, "single_hop")
    before = _dump(conn)
    changes = conn.total_changes
    hop_again = _store(
        conn,
        client_mode="single_hop",
        destination_node_url=_URL_AGAIN,
        identity_id=None,
    )
    _quiet(hop_again, "single_hop")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    blind = _store(conn, client_mode="blind_single_hop", identity_id="")
    _quiet(blind, "blind_single_hop")
    before = _dump(conn)
    changes = conn.total_changes
    blind_again = _store(
        conn,
        client_mode="blind_single_hop",
        destination_node_url=_URL_AGAIN,
        status="status-session-again",
    )
    _quiet(blind_again, "blind_single_hop")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(conn, relay_session_id="sess-2")
    _quiet(other, "direct", "sess-2")
    before = _dump(conn)
    changes = conn.total_changes
    other_again = _store(
        conn,
        relay_session_id="sess-2",
        destination_node_url=_URL_AGAIN,
        identity_id=_IDENTITY,
    )
    _quiet(other_again, "direct", "sess-2")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "field_missing", relay_session_id="")
    _refuses(conn, "field_missing", destination_node_url="")
    _refuses(conn, "field_missing", status=None)
    _refuses(conn, "bad_mode", client_mode="")
    _refuses(conn, "bad_mode", client_mode="multi_hop")
    _refuses(conn, "bad_mode", client_mode="DIRECT")
    _refuses(conn, "identity_visible", client_mode="blind_single_hop", identity_id=_IDENTITY)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [BLIND, DIRECT, HOP, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_relay_session" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("field_missing", {"relay_session_id": ""}),
        ("field_missing", {"relay_session_id": None}),
        ("field_missing", {"relay_id": ""}),
        ("field_missing", {"destination_node_id": ""}),
        ("field_missing", {"destination_node_url": ""}),
        ("field_missing", {"status": ""}),
        ("field_missing", {"lease_started_at": ""}),
        ("field_missing", {"lease_expires_at": None}),
        ("field_missing", {"last_activity_at": ""}),
        ("bad_mode", {"client_mode": ""}),
        ("bad_mode", {"client_mode": None}),
        ("bad_mode", {"client_mode": "multi_hop"}),
        ("bad_mode", {"client_mode": " "}),
        ("identity_visible", {"client_mode": "blind_single_hop", "identity_id": _IDENTITY}),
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
    _refuses(conn, "field_missing", destination_node_url=None)
    _refuses(conn, "bad_mode", client_mode="multi_hop")
    _refuses(
        conn,
        "identity_visible",
        client_mode="blind_single_hop",
        identity_id=_IDENTITY,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_relay_session").fetchone()[0]
    assert count == 0
    assert _URL not in before
    assert "multi_hop" not in before


def test_a_result_that_is_not_a_session_writes_nothing() -> None:
    original = live.check_relay_session
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "relay"
        return result

    live.check_relay_session = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_relay_session = original
    assert created["kind"] == "relay"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_relay_session
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_relay_session = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_session = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_relay_session
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_relay_session = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_session = original
    assert _tables(conn) == []


def test_a_mode_outside_the_three_is_history_rewrite() -> None:
    original = live.check_relay_session
    conn = _private()

    def deferred(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["client_mode"] = "multi_hop"
        return result

    live.check_relay_session = deferred
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_session = original
    assert _tables(conn) == []
    assert "multi_hop" not in _dump(conn)


def test_a_missing_session_id_is_history_rewrite() -> None:
    original = live.check_relay_session
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["relay_session_id"]
        return result

    live.check_relay_session = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_session = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_relay_session
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = "yes"
        return result

    live.check_relay_session = noisy
    try:
        created = _store(conn)
    finally:
        live.check_relay_session = original
    assert created["readable"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_session
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_relay_session = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_session = original
    assert _tables(conn) == []


def test_a_different_relay_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_session (
            relay_session_id, client_mode, relay_id, destination_node_id, readable
        ) VALUES ('sess-1', 'direct', 'relay-other', 'node-1', 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("sess-1", "direct", "relay-other", "node-1", 1)]


def test_a_different_destination_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_session (
            relay_session_id, client_mode, relay_id, destination_node_id, readable
        ) VALUES ('sess-1', 'direct', 'relay-1', 'node-other', 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("sess-1", "direct", "relay-1", "node-other", 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_session (
            relay_session_id, client_mode, relay_id, destination_node_id, readable
        ) VALUES ('sess-1', 'direct', 'relay-1', 'node-1', 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("sess-1", "direct", "relay-1", "node-1", 0)]


def test_a_leaked_record_stays_off_the_row() -> None:
    original = live.check_relay_session
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["destination_node_url"] = "leaked-url"
        result["status"] = "leaked-status"
        result["lease_started_at"] = "leaked-lease"
        result["identity_id"] = _IDENTITY
        return result

    live.check_relay_session = leaked
    try:
        created = _store(conn)
    finally:
        live.check_relay_session = original
    assert created["kind"] == "relay_session"
    assert created["relay_session_id"] == "sess-1"
    assert created["client_mode"] == "direct"
    assert created["stored"] is False
    assert _rows(conn) == [DIRECT]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "sess-1" in dumped
    assert "direct" in dumped


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_relay_session SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_relay_session")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [DIRECT]
