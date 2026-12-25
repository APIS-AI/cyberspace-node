"""A relay lease is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_relay_lease as live  # noqa: E402
import sprawl_relay_lease as lease_check  # noqa: E402


COLUMNS = [
    "relay_session_id",
    "relay_id",
    "action",
    "bounded",
    "readable",
]

STARTED = 1_700_000_000
NOW = 1_700_001_000
EXPIRES = 1_700_003_600

OPEN = ("sess-lease-1", "relay-lease-a", "open", 1, 1)
RENEW = ("sess-lease-1", "relay-lease-a", "renew", 1, 1)
REPLACE = ("sess-lease-1", "relay-lease-b", "replace", 1, 1)
CLOSE = ("sess-lease-1", "relay-lease-a", "close", 1, 1)
OTHER = ("sess-lease-2", "relay-lease-a", "open", 1, 1)

_FIELDS = {
    "relay_session_id": "sess-lease-1",
    "relay_id": "relay-lease-a",
    "action": "open",
    "lease_started_at": STARTED,
    "now_at": NOW,
    "lease_expires_at": EXPIRES,
    "per_packet": False,
    "constant_rotation": False,
    "holds_sol": False,
    "writes_balance": False,
    "routes_sol": False,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-relay-lease-")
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
    return live.store_relay_lease(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT relay_session_id, relay_id, action, bounded, readable
            FROM live_relay_lease
            ORDER BY relay_session_id, relay_id, action
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except lease_check.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    action: str = "open",
    relay_id: str = "relay-lease-a",
    session_id: str = "sess-lease-1",
) -> None:
    assert result == {
        "kind": "relay_lease",
        "readable": True,
        "stored": False,
        "action": action,
        "bounded": True,
        "relay_session_id": session_id,
        "relay_id": relay_id,
    }
    rendered = repr(result)
    assert "1700003600" not in rendered
    assert "lease_started_at" not in result
    assert "now_at" not in result
    assert "lease_expires_at" not in result
    assert "per_packet" not in result
    assert "constant_rotation" not in result


def _stays_off(dumped: str) -> None:
    assert "1700000000" not in dumped
    assert "1700001000" not in dumped
    assert "1700003600" not in dumped
    assert "lease_started_at" not in dumped
    assert "lease_expires_at" not in dumped
    assert "now_at" not in dumped
    assert "per_packet" not in dumped
    assert "constant_rotation" not in dumped
    assert "clock-secret" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_node_relay_mode" not in dumped
    assert "participant_positions" not in dumped


def test_a_lease_records_the_bound_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_relay_lease"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_relay_lease)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "start" not in lowered
        assert "expir" not in lowered
        assert "now" not in lowered
        assert "packet" not in lowered
        assert "rotation" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "signature" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, now_at=EXPIRES - 1, per_packet=False, constant_rotation=False)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    renewed = _store(conn, action="renew")
    _quiet(renewed, action="renew")
    before = _dump(conn)
    changes = conn.total_changes
    renewed_again = _store(conn, action="renew", now_at=STARTED)
    _quiet(renewed_again, action="renew")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    replaced = _store(conn, action="replace", relay_id="relay-lease-b")
    _quiet(replaced, action="replace", relay_id="relay-lease-b")
    closed = _store(conn, action="close")
    _quiet(closed, action="close")
    other = _store(conn, relay_session_id="sess-lease-2")
    _quiet(other, session_id="sess-lease-2")
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "field_missing", relay_session_id="")
    _refuses(conn, "field_missing", relay_session_id=None)
    _refuses(conn, "field_missing", relay_id="")
    _refuses(conn, "field_missing", relay_id=None)
    _refuses(conn, "field_missing", lease_started_at="1700000000")
    _refuses(conn, "field_missing", lease_started_at=True)
    _refuses(conn, "field_missing", now_at=1.5)
    _refuses(conn, "field_missing", lease_expires_at=False)
    _refuses(conn, "bad_action", action="spin")
    _refuses(conn, "bad_action", action="")
    _refuses(conn, "bad_action", action=None)
    _refuses(conn, "lease_unbounded", lease_expires_at=None)
    _refuses(conn, "lease_unbounded", lease_expires_at=STARTED)
    _refuses(conn, "lease_not_started", now_at=STARTED - 1)
    _refuses(conn, "lease_expired", now_at=EXPIRES)
    _refuses(conn, "lease_expired", now_at=EXPIRES + 1)
    _refuses(conn, "rotation_deferred", per_packet=True)
    _refuses(conn, "rotation_deferred", constant_rotation=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CLOSE, OPEN, RENEW, REPLACE, OTHER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "sess-lease-1" in dumped
    assert "relay-lease-b" in dumped
    assert "live_relay_lease" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("field_missing", {"relay_session_id": ""}),
        ("field_missing", {"relay_id": None}),
        ("field_missing", {"lease_started_at": None}),
        ("field_missing", {"now_at": "1700001000"}),
        ("field_missing", {"lease_expires_at": 1.5}),
        ("bad_action", {"action": "spin"}),
        ("bad_action", {"action": "OPEN"}),
        ("bad_action", {"action": None}),
        ("lease_unbounded", {"lease_expires_at": None}),
        ("lease_unbounded", {"lease_expires_at": STARTED - 1}),
        ("lease_not_started", {"now_at": STARTED - 1}),
        ("lease_expired", {"now_at": EXPIRES}),
        ("rotation_deferred", {"per_packet": True}),
        ("rotation_deferred", {"constant_rotation": True}),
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
    _refuses(conn, "lease_unbounded", lease_expires_at=None)
    _refuses(conn, "rotation_deferred", constant_rotation=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_relay_lease").fetchone()[0]
    assert count == 0
    assert "1700003600" not in before


def test_a_result_that_is_not_a_lease_writes_nothing() -> None:
    original = live.check_relay_lease
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "lease"
        return result

    live.check_relay_lease = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_relay_lease = original
    assert created["kind"] == "lease"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_relay_lease
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_relay_lease = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_lease = original
    assert _tables(conn) == []


def test_a_stored_result_is_history_rewrite() -> None:
    original = live.check_relay_lease
    conn = _private()

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_relay_lease = stored
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_lease = original
    assert _tables(conn) == []


def test_a_missing_action_is_history_rewrite() -> None:
    original = live.check_relay_lease
    conn = _private()

    def missing(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["action"]
        return result

    live.check_relay_lease = missing
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_lease = original
    assert _tables(conn) == []


def test_an_unknown_action_is_history_rewrite() -> None:
    original = live.check_relay_lease
    conn = _private()

    def unknown(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["action"] = "spin"
        return result

    live.check_relay_lease = unknown
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_lease = original
    assert _tables(conn) == []


def test_a_bounded_bit_that_is_not_true_is_history_rewrite() -> None:
    original = live.check_relay_lease
    conn = _private()

    def open_ended(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bounded"] = False
        return result

    live.check_relay_lease = open_ended
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_lease = original
    assert _tables(conn) == []


def test_a_result_that_is_not_quiet_writes_nothing() -> None:
    original = live.check_relay_lease
    conn = _private()

    def noisy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["bounded"] = "yes"
        return result

    live.check_relay_lease = noisy
    try:
        created = _store(conn)
    finally:
        live.check_relay_lease = original
    assert created["bounded"] == "yes"
    assert _tables(conn) == []


def test_a_balance_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_lease
    conn = _private()

    def funded(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_relay_lease = funded
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_lease = original
    assert _tables(conn) == []


def test_a_missing_session_on_the_result_is_history_rewrite() -> None:
    original = live.check_relay_lease
    conn = _private()

    def blank(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["relay_session_id"] = ""
        return result

    live.check_relay_lease = blank
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_relay_lease = original
    assert _tables(conn) == []


def test_a_different_bounded_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_lease (
            relay_session_id, relay_id, action, bounded, readable
        ) VALUES ('sess-lease-1', 'relay-lease-a', 'open', 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("sess-lease-1", "relay-lease-a", "open", 0, 1)]


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_relay_lease (
            relay_session_id, relay_id, action, bounded, readable
        ) VALUES ('sess-lease-1', 'relay-lease-a', 'renew', 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", action="renew")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("sess-lease-1", "relay-lease-a", "renew", 1, 0)]


def test_a_leaked_clock_stays_off_the_row() -> None:
    original = live.check_relay_lease
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["lease_started_at"] = "clock-secret"
        result["now_at"] = NOW
        result["lease_expires_at"] = EXPIRES
        result["per_packet"] = True
        result["constant_rotation"] = True
        return result

    live.check_relay_lease = leaked
    try:
        created = _store(conn)
    finally:
        live.check_relay_lease = original
    assert created["kind"] == "relay_lease"
    assert created["lease_started_at"] == "clock-secret"
    assert _rows(conn) == [OPEN]
    _stays_off(_dump(conn))


def test_the_table_is_append_only() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    try:
        conn.execute("UPDATE live_relay_lease SET readable = 0")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("update")
    try:
        conn.execute("DELETE FROM live_relay_lease")
    except sqlite3.IntegrityError as exc:
        assert "append_only" in str(exc)
    else:
        raise AssertionError("delete")
    assert _dump(conn) == before
    assert _rows(conn) == [OPEN]


def test_positional_call_is_type_error() -> None:
    conn = _private()
    try:
        live.store_relay_lease(conn, "sess-lease-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("positional")
    assert _tables(conn) == []
