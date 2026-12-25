"""A message kind is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_envelope_kind as kinds  # noqa: E402
import sprawl_live_message_kind as live  # noqa: E402


COLUMNS = [
    "message_kind",
    "v1",
    "future",
    "ignorable",
    "cross_node_required",
    "delivered",
    "throttled",
    "readable",
]

CHAT = ("chat", 1, 0, 0, 0, 1, 0, 1)
CHAT_HELD = ("chat", 1, 0, 0, 0, 0, 0, 1)
CHAT_SLOW = ("chat", 1, 0, 0, 0, 1, 1, 1)
MOVEMENT = ("movement", 0, 1, 1, 0, 1, 0, 1)
UNKNOWN = ("not_a_kind", 0, 0, 1, 0, 0, 0, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-message-kind-")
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
        "message_kind": "chat",
        "deliver": True,
        "subscribed": True,
        "infinite_backlog": False,
        "throttled": False,
        "server_balance": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_message_kind(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT message_kind, v1, future, ignorable, cross_node_required,
                   delivered, throttled, readable
            FROM live_message_kind
            ORDER BY message_kind, delivered, throttled
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except kinds.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(
    result: dict[str, object],
    *,
    message_kind: str = "chat",
    v1: bool = True,
    future: bool = False,
    ignorable: bool = False,
    delivered: bool = True,
    throttled: bool = False,
) -> None:
    assert result["kind"] == "message_kind"
    assert result["message_kind"] == message_kind
    assert result["v1"] is v1
    assert result["future"] is future
    assert result["ignorable"] is ignorable
    assert result["cross_node_required"] is False
    assert result["delivered"] is delivered
    assert result["throttled"] is throttled
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "server_balance" not in result
    assert "infinite_backlog" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "backlog" not in dumped
    assert "server_balance" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_common_envelope" not in dumped
    assert "participant_positions" not in dumped


def test_a_kind_records_the_flags_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert _tables(conn) == ["live_message_kind"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_message_kind)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "backlog" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, server_balance=False)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    held = _store(conn, deliver=False, subscribed=False)
    _quiet(held, delivered=False)
    slow = _store(conn, throttled=True)
    _quiet(slow, throttled=True)
    movement = _store(conn, message_kind="movement")
    _quiet(
        movement,
        message_kind="movement",
        v1=False,
        future=True,
        ignorable=True,
    )
    unknown = _store(conn, message_kind="not_a_kind")
    _quiet(
        unknown,
        message_kind="not_a_kind",
        v1=False,
        ignorable=True,
        delivered=False,
    )
    before = _dump(conn)
    changes = conn.total_changes
    repeated = _store(conn, message_kind="movement")
    _quiet(
        repeated,
        message_kind="movement",
        v1=False,
        future=True,
        ignorable=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "field_missing", message_kind="")
    _refuses(conn, "field_missing", message_kind=None)
    _refuses(conn, "not_subscribed", deliver=True, subscribed=False)
    _refuses(conn, "infinite_backlog", infinite_backlog=True)
    _refuses(conn, "server_balance", server_balance=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CHAT_HELD, CHAT, CHAT_SLOW, MOVEMENT, UNKNOWN]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "live_message_kind" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("field_missing", {"message_kind": ""}),
        ("field_missing", {"message_kind": None}),
        ("not_subscribed", {"deliver": True, "subscribed": False}),
        ("infinite_backlog", {"infinite_backlog": True}),
        ("server_balance", {"server_balance": True}),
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
    _refuses(conn, "infinite_backlog", infinite_backlog=True)
    _refuses(conn, "server_balance", server_balance=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_message_kind").fetchone()[0] == 0


def test_a_result_that_is_not_a_kind_writes_nothing() -> None:
    original = live.check_message_kind
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "envelope"
        return result

    live.check_message_kind = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_message_kind = original
    assert created["kind"] == "envelope"
    assert _tables(conn) == []


def test_an_unreadable_result_is_history_rewrite() -> None:
    original = live.check_message_kind
    conn = _private()

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_message_kind = unreadable
    try:
        _refuses(conn, "history_rewrite")
    finally:
        live.check_message_kind = original
    assert _tables(conn) == []


def test_a_different_v1_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_message_kind (
            message_kind, v1, future, ignorable, cross_node_required,
            delivered, throttled, readable
        ) VALUES ('chat', 0, 0, 0, 0, 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("chat", 0, 0, 0, 0, 1, 0, 1)]


def test_a_leaked_balance_flag_stays_off_the_row() -> None:
    original = live.check_message_kind
    conn = _private()

    def leaked(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["server_balance"] = True
        result["infinite_backlog"] = True
        return result

    live.check_message_kind = leaked
    try:
        created = _store(conn)
    finally:
        live.check_message_kind = original
    assert created["kind"] == "message_kind"
    assert created["message_kind"] == "chat"
    assert _rows(conn) == [CHAT]
    dumped = _dump(conn)
    assert "backlog" not in dumped
    assert "server_balance" not in dumped


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "field_missing", message_kind="")
    assert "live_message_kind" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [CHAT]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_message_kind SET readable = 0",
        "DELETE FROM live_message_kind",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_message_kind_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_message_kind(conn, "chat")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("message_kind")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_message_kind.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    schema = source.split("CREATE TABLE", 1)[1].split('"""', 1)[0].lower()
    assert "backlog" not in schema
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
    again = _store(conn, throttled=False)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [CHAT]
