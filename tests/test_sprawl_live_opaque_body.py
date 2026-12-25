"""An opaque body is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_envelope_body as body  # noqa: E402
import sprawl_live_opaque_body as live  # noqa: E402


COLUMNS = [
    "reason",
    "opaque",
    "fields_preserved",
    "readable",
]

PLAIN = ("", 1, 1, 1)
AUTH = ("auth", 1, 1, 1)
LOCK = ("lock", 1, 1, 1)
REGISTRY = ("registry", 1, 1, 1)
ROUTING = ("routing", 1, 1, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-opaque-body-")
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
    fields: dict[str, object] = {
        "interpreted": False,
        "reason": "opaque-body-secret",
        "unknown_field_dropped": False,
        "unknown_kind_fatal": False,
        "names_renderer": False,
        "names_media": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    fields.update(overrides)
    return live.store_opaque_body(conn, **fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT reason, opaque, fields_preserved, readable
            FROM live_opaque_body
            ORDER BY reason
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except body.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object], *, reason: str | None = None) -> None:
    assert result["kind"] == "opaque_body"
    assert result["opaque"] is True
    assert result["fields_preserved"] is True
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "body" not in result
    assert "signature" not in result
    assert "balance" not in result
    if reason is None:
        assert "reason" not in result
        assert "limited_to" not in result
    else:
        assert result["reason"] == reason
        assert result["limited_to"] == reason
    rendered = repr(result)
    assert "opaque-body-secret" not in rendered


def _stays_off(dumped: str) -> None:
    assert "opaque-body-secret" not in dumped
    assert "opaque-body-again" not in dumped
    assert "opaque-meaning-secret" not in dumped
    assert "opaque-leaked-body" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_lock_envelope" not in dumped
    assert "participant_positions" not in dumped


def test_a_body_records_opacity_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_opaque_body"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_opaque_body)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert lowered != "body"
        assert "limited" not in lowered
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "media" not in lowered
        assert "renderer" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, reason="opaque-body-again")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "opaque-body-again" not in _dump(conn)
    auth = _store(conn, interpreted=True, reason="auth")
    _quiet(auth, reason="auth")
    before = _dump(conn)
    changes = conn.total_changes
    auth_again = _store(conn, interpreted=True, reason="auth")
    _quiet(auth_again, reason="auth")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    routing = _store(conn, interpreted=True, reason="routing")
    _quiet(routing, reason="routing")
    registry = _store(conn, interpreted=True, reason="registry")
    _quiet(registry, reason="registry")
    locked = _store(conn, interpreted=True, reason="lock")
    _quiet(locked, reason="lock")
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "body_interpreted", interpreted=True, reason="opaque-meaning-secret")
    _refuses(conn, "body_interpreted", interpreted=True, reason=None)
    _refuses(conn, "body_interpreted", interpreted=True, reason="")
    _refuses(conn, "field_dropped", unknown_field_dropped=True)
    _refuses(conn, "kind_fatal", unknown_kind_fatal=True)
    _refuses(conn, "renderer", names_renderer=True)
    _refuses(conn, "raw_media", names_media=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PLAIN, AUTH, LOCK, REGISTRY, ROUTING]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_opaque_body" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("body_interpreted", {"interpreted": True, "reason": "opaque-meaning-secret"}),
        ("body_interpreted", {"interpreted": True, "reason": None}),
        ("body_interpreted", {"interpreted": True, "reason": ""}),
        ("field_dropped", {"unknown_field_dropped": True}),
        ("kind_fatal", {"unknown_kind_fatal": True}),
        ("renderer", {"names_renderer": True}),
        ("raw_media", {"names_media": True}),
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
    _refuses(conn, "body_interpreted", interpreted=True, reason="meaning")
    _refuses(conn, "field_dropped", unknown_field_dropped=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    count = conn.execute("SELECT COUNT(*) FROM live_opaque_body").fetchone()[0]
    assert count == 0
    assert "opaque-body-secret" not in before
    assert "meaning" not in before


def test_a_result_that_is_not_a_body_writes_nothing() -> None:
    original = live.check_opaque_body
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "envelope"
        return result

    live.check_opaque_body = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_opaque_body = original
    assert created["kind"] == "envelope"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_opaque_body
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_opaque_body = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_opaque_body = original
    assert _tables(conn) == []


def test_an_interpreted_body_result_is_history_rewrite() -> None:
    original = live.check_opaque_body
    conn = _private()

    def opened(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["opaque"] = False
        return result

    live.check_opaque_body = opened
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_opaque_body = original
    assert _tables(conn) == []


def test_a_dropped_field_result_is_history_rewrite() -> None:
    original = live.check_opaque_body
    conn = _private()

    def dropped(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["fields_preserved"] = False
        return result

    live.check_opaque_body = dropped
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_opaque_body = original
    assert _tables(conn) == []


def test_a_missing_opaque_bit_writes_nothing() -> None:
    original = live.check_opaque_body
    conn = _private()

    def nameless(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        del result["opaque"]
        return result

    live.check_opaque_body = nameless
    try:
        created = _store(conn)
    finally:
        live.check_opaque_body = original
    assert "opaque" not in created
    assert _tables(conn) == []


def test_a_reason_outside_the_limited_set_is_history_rewrite() -> None:
    original = live.check_opaque_body
    conn = _private()

    def named(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reason"] = "opaque-meaning-secret"
        result["limited_to"] = "opaque-meaning-secret"
        return result

    live.check_opaque_body = named
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_opaque_body = original
    assert _tables(conn) == []
    assert "opaque-meaning-secret" not in _dump(conn)


def test_a_limit_that_does_not_match_is_history_rewrite() -> None:
    original = live.check_opaque_body
    conn = _private()

    def mismatched(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["reason"] = "auth"
        result["limited_to"] = "routing"
        return result

    live.check_opaque_body = mismatched
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_opaque_body = original
    assert _tables(conn) == []


def test_a_different_opaque_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_opaque_body (
            reason, opaque, fields_preserved, readable
        ) VALUES ('', 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("", 0, 1, 1)]


def test_a_different_fields_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_opaque_body (
            reason, opaque, fields_preserved, readable
        ) VALUES ('auth', 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", interpreted=True, reason="auth")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("auth", 1, 0, 1)]


def test_a_leaked_body_stays_off_the_row() -> None:
    original = live.check_opaque_body
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["body"] = "opaque-leaked-body"
        return result

    live.check_opaque_body = leaked
    try:
        created = _store(conn)
    finally:
        live.check_opaque_body = original
    assert created["kind"] == "opaque_body"
    assert created["opaque"] is True
    assert _rows(conn) == [PLAIN]
    dumped = _dump(conn)
    assert "opaque-leaked-body" not in dumped
    assert "opaque-body-secret" not in dumped


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "body_interpreted", interpreted=True, reason="nope")
    assert "live_opaque_body" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [PLAIN]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_opaque_body SET readable = 0",
        "DELETE FROM live_opaque_body",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_opaque_body_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_opaque_body(conn, False)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("opaque_body")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_body_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_opaque_body.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "limited_to" not in schema
    assert "lamport" not in schema
    assert "balance" not in schema
    assert "signature" not in schema
    assert "fee" not in schema
    assert "reason text not null" in schema
    assert "opaque integer not null" in schema
    assert "fields_preserved integer not null" in schema
    assert "readable integer not null" in schema


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, reason="opaque-body-again")
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PLAIN]
    assert "opaque-body-again" not in before
    auth = _store(conn, interpreted=True, reason="auth")
    _quiet(auth, reason="auth")
    before = _dump(conn)
    changes = conn.total_changes
    auth_again = _store(conn, interpreted=True, reason="auth")
    _quiet(auth_again, reason="auth")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [PLAIN, AUTH]
