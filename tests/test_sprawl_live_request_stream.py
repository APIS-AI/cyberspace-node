from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_request_stream as live  # noqa: E402
import sprawl_request_stream as stream  # noqa: E402


COLUMNS = [
    "request_id",
    "request_state",
    "stream_open",
    "access_removed",
    "one_shot",
    "future_blocked",
    "authorized_once",
    "plugin_creates",
]

PENDING = ("req-1", "pending", 0, 0, 0, 0, 0, 0)
ONGOING = ("req-1", "accepted", 1, 0, 0, 0, 0, 0)
ONE_SHOT = ("req-1", "accepted", 0, 0, 1, 1, 1, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-request-stream-")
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
        "request_id": "req-1",
        "request_state": "pending",
        "ongoing": False,
        "stream_open": False,
        "keep_open": False,
        "new_request_accepted": False,
        "plugin_bypass": False,
        "fake_consent": False,
        "dependency_access": False,
        "hidden_channel": False,
        "plugin_may_create": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_request_stream(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT request_id, request_state, stream_open, access_removed,
                   one_shot, future_blocked, authorized_once, plugin_creates
            FROM live_request_stream
            ORDER BY request_id, request_state, stream_open, one_shot,
                     future_blocked, authorized_once, plugin_creates
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except stream.StreamError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "request_stream"
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert result["consent_bypassed"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "request_id" not in result


def _stays_off(dumped: str) -> None:
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "req-hidden" not in dumped
    assert "live_request_effect" not in dumped
    assert "CREATE TABLE live_request " not in dumped


def test_a_stream_records_the_grant_and_does_not_open_one() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["stream_open"] is False
    assert created["access_removed"] is False
    assert created["one_shot"] is False
    assert created["future_blocked"] is False
    assert created["authorized_once"] is False
    assert created["plugin_creates"] is False
    assert _tables(conn) == ["live_request_stream"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_request_stream)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        for banned in ("lamport", "balance", "fee", "sol", "credit", "signature", "payload"):
            assert banned not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, ongoing=True, new_request_accepted=True)
    _quiet(again)
    assert again["stream_open"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_state", request_state="withdrawn")
    _refuses(conn, "not_accepted", stream_open=True)
    _refuses(conn, "stays_open", request_state="revoked", keep_open=True)
    _refuses(conn, "bypass", request_id="req-hidden", plugin_bypass=True)
    _refuses(conn, "fake_consent", fake_consent=True)
    _refuses(conn, "dependency", dependency_access=True)
    _refuses(conn, "hidden_channel", hidden_channel=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    ongoing = _store(conn, request_state="accepted", ongoing=True)
    _quiet(ongoing)
    assert ongoing["stream_open"] is True
    assert ongoing["one_shot"] is False
    assert ongoing["future_blocked"] is False
    assert ongoing["authorized_once"] is False
    assert ongoing["access_removed"] is False
    opened = conn.total_changes
    same = _store(conn, request_state="accepted", ongoing=True)
    _quiet(same)
    assert conn.total_changes == opened
    _refuses(
        conn,
        "history_rewrite",
        request_state="accepted",
        ongoing=True,
        plugin_may_create=True,
    )
    assert conn.total_changes == opened
    one_shot = _store(conn, request_state="accepted")
    _quiet(one_shot)
    assert one_shot["one_shot"] is True
    assert one_shot["stream_open"] is False
    assert one_shot["future_blocked"] is True
    assert one_shot["authorized_once"] is True
    assert one_shot["access_removed"] is False
    for closed in ("declined", "expired"):
        removed = _store(conn, request_state=closed, ongoing=True)
        _quiet(removed)
        assert removed["access_removed"] is True
        assert removed["stream_open"] is False
        assert removed["one_shot"] is False
        assert removed["future_blocked"] is False
        same_closed = _store(conn, request_state=closed)
        _quiet(same_closed)
        assert same_closed["access_removed"] is True
    revoked = _store(conn, request_state="revoked")
    _quiet(revoked)
    assert revoked["access_removed"] is True
    assert revoked["stream_open"] is False
    assert revoked["future_blocked"] is True
    released = _store(conn, request_state="revoked", new_request_accepted=True)
    _quiet(released)
    assert released["access_removed"] is True
    assert released["future_blocked"] is False
    assert released["stream_open"] is False
    plugin = _store(
        conn,
        request_id="req-2",
        request_state="accepted",
        ongoing=True,
        plugin_may_create=True,
    )
    _quiet(plugin)
    assert plugin["plugin_creates"] is True
    assert plugin["stream_open"] is True
    assert plugin["consent_bypassed"] is False
    assert _rows(conn) == [
        ONE_SHOT,
        ONGOING,
        ("req-1", "declined", 0, 1, 0, 0, 0, 0),
        ("req-1", "expired", 0, 1, 0, 0, 0, 0),
        PENDING,
        ("req-1", "revoked", 0, 1, 0, 0, 0, 0),
        ("req-1", "revoked", 0, 1, 0, 1, 0, 0),
        ("req-2", "accepted", 1, 0, 0, 0, 0, 1),
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "req-1" in dumped


def test_a_refused_stream_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_state", {"request_state": "withdrawn"}),
        ("bad_state", {"request_state": ""}),
        ("bad_state", {"request_state": None}),
        ("not_accepted", {"stream_open": True}),
        ("not_accepted", {"request_state": "declined", "stream_open": True}),
        ("not_accepted", {"request_state": "expired", "stream_open": True}),
        ("stays_open", {"request_state": "revoked", "keep_open": True}),
        ("bypass", {"plugin_bypass": True, "request_id": "req-hidden"}),
        ("fake_consent", {"fake_consent": True}),
        ("dependency", {"dependency_access": True}),
        ("hidden_channel", {"hidden_channel": True}),
        ("holds_sol", {"holds_sol": True, "request_id": ""}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "req-1" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bypass", request_id="req-hidden", plugin_bypass=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "not_accepted", stream_open=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_request_stream").fetchone()[0] == 0


def test_a_missing_request_id_writes_nothing() -> None:
    conn = _private()
    for missing in (None, "", 7):
        _refuses(conn, "id_missing", request_id=missing)
        assert _tables(conn) == []
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "id_missing", request_id="")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_request_stream").fetchone()[0] == 0


def test_a_changed_plugin_grant_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_request_stream (
            request_id, request_state, stream_open, access_removed, one_shot,
            future_blocked, authorized_once, plugin_creates
        ) VALUES ('req-1', 'pending', 0, 0, 0, 0, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(conn, "bypass", request_id="req-hidden", plugin_bypass=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("req-1", "pending", 0, 0, 0, 0, 0, 1)]
    other = _store(conn, request_state="accepted", ongoing=True)
    _quiet(other)
    assert other["stream_open"] is True
    assert other["plugin_creates"] is False
    assert _rows(conn) == [
        ONGOING,
        ("req-1", "pending", 0, 0, 0, 0, 0, 1),
    ]
    _stays_off(_dump(conn))


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_request_stream
    for field in ("stream_open", "stored", "plugin_creates", "consent_bypassed"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_request_stream = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_request_stream = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "req-1" not in dumped
        _stays_off(dumped)


def test_a_recorded_state_that_is_not_text_writes_nothing() -> None:
    original = live.check_request_stream
    conn = _private()

    def not_text(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["request_state"] = 7
        return result

    live.check_request_stream = not_text
    try:
        created = _store(conn)
    finally:
        live.check_request_stream = original
    assert created["request_state"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []

    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "request"
        return result

    live.check_request_stream = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_request_stream = original
    assert created["kind"] == "request"
    assert _tables(conn) == []

    conn = _private()

    def swapped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["request_state"] = "accepted"
        return result

    live.check_request_stream = swapped
    try:
        created = _store(conn)
    finally:
        live.check_request_stream = original
    assert created["request_state"] == "accepted"
    assert created["stream_open"] is False
    assert _tables(conn) == []
    assert "req-1" not in _dump(conn)


def test_a_bypass_or_stored_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_request_stream

    def claimed_bypass(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["consent_bypassed"] = True
        return result

    live.check_request_stream = claimed_bypass
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_request_stream = original

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_request_stream = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_request_stream = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_request_stream = claimed_bypass
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [PENDING]
    finally:
        live.check_request_stream = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "bypass", request_id="req-hidden", plugin_bypass=True)
    assert "live_request_stream" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [PENDING]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_request_stream SET plugin_creates = 1",
        "DELETE FROM live_request_stream",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_request_stream_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_request_stream(conn, "req-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("stream")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_request_stream.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "socket" not in source
    assert "subprocess" not in source
    assert "sprawl_node_runtime" not in source
    assert "live_request_effect" not in source
