"""An affordance socket is stored only after the check accepts it."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_affordance as live  # noqa: E402
import sprawl_telemetry_affordance as telemetry  # noqa: E402


COLUMNS = [
    "object_id",
    "affordance",
    "channel",
    "subscribes",
    "readable",
    "raw_media",
]

HARD = ("rover-1", "telemetry_socket", "pose", "hard", 1, 0)
GHOST = ("rover-1", "telemetry_socket", "pose", "ghost", 1, 0)
OTHER_OBJECT = ("artifact-9", "telemetry_socket", "pose", "hard", 1, 0)
OTHER_AFFORDANCE = ("rover-1", "heat_curve", "pose", "hard", 1, 0)
OTHER_CHANNEL = ("rover-1", "telemetry_socket", "temperature", "hard", 1, 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-affordance-")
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
        "object_id": "rover-1",
        "affordance": "telemetry_socket",
        "channel": "pose",
        "subscribes": "hard",
        "raw_video": False,
        "full_stream": False,
        "renderer_defined": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_affordance(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(row)
        for row in conn.execute(
            """
            SELECT object_id, affordance, channel, subscribes, readable, raw_media
            FROM live_affordance
            ORDER BY object_id, affordance, channel, subscribes
            """
        )
    ]


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except telemetry.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "affordance"
    assert result["readable"] is True
    assert result["raw_media"] is False
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result
    assert "balance" not in result
    assert "lamport" not in result


def _stays_off(dumped: str) -> None:
    assert "raw_video" not in dumped
    assert "full_stream" not in dumped
    assert "renderer" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "fee" not in dumped
    assert "live_soft_telemetry" not in dumped
    assert "participant_positions" not in dumped


def test_a_socket_records_the_four_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["object_id"] == "rover-1"
    assert created["affordance"] == "telemetry_socket"
    assert created["channel"] == "pose"
    assert created["subscribes"] == "hard"
    assert _tables(conn) == ["live_affordance"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_affordance)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, raw_video=False, full_stream=False)
    _quiet(again)
    assert again["object_id"] == "rover-1"
    assert again["subscribes"] == "hard"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "id_missing", object_id="")
    _refuses(conn, "id_missing", object_id=None)
    _refuses(conn, "id_missing", object_id=1)
    _refuses(conn, "id_missing", affordance="")
    _refuses(conn, "id_missing", affordance=None)
    _refuses(conn, "id_missing", affordance=1)
    _refuses(conn, "id_missing", channel="")
    _refuses(conn, "id_missing", channel=None)
    _refuses(conn, "id_missing", channel=1)
    _refuses(conn, "bad_subscribe", subscribes="")
    _refuses(conn, "bad_subscribe", subscribes=None)
    _refuses(conn, "bad_subscribe", subscribes="soft")
    _refuses(conn, "bad_subscribe", subscribes=True)
    _refuses(conn, "raw_media", raw_video=True)
    _refuses(conn, "raw_media", full_stream=True)
    _refuses(conn, "renderer", renderer_defined=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other_object = _store(conn, object_id="artifact-9")
    _quiet(other_object)
    assert other_object["object_id"] == "artifact-9"
    other_affordance = _store(conn, affordance="heat_curve")
    _quiet(other_affordance)
    assert other_affordance["affordance"] == "heat_curve"
    other_channel = _store(conn, channel="temperature")
    _quiet(other_channel)
    assert other_channel["channel"] == "temperature"
    other_mode = _store(conn, subscribes="ghost")
    _quiet(other_mode)
    assert other_mode["subscribes"] == "ghost"
    repeat_changes = conn.total_changes
    repeat_dump = _dump(conn)
    repeated = _store(conn, subscribes="ghost")
    _quiet(repeated)
    assert repeated["subscribes"] == "ghost"
    assert _dump(conn) == repeat_dump
    assert conn.total_changes == repeat_changes
    assert _rows(conn) == [
        OTHER_OBJECT,
        OTHER_AFFORDANCE,
        GHOST,
        HARD,
        OTHER_CHANNEL,
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "rover-1" in dumped
    assert "telemetry_socket" in dumped


def test_a_refusal_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"object_id": ""}),
        ("id_missing", {"object_id": None}),
        ("id_missing", {"affordance": ""}),
        ("id_missing", {"affordance": 1}),
        ("id_missing", {"channel": ""}),
        ("id_missing", {"channel": None}),
        ("bad_subscribe", {"subscribes": ""}),
        ("bad_subscribe", {"subscribes": "soft"}),
        ("bad_subscribe", {"subscribes": None}),
        ("bad_subscribe", {"subscribes": True}),
        ("raw_media", {"raw_video": True}),
        ("raw_media", {"full_stream": True}),
        ("renderer", {"renderer_defined": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "rover-1" not in dumped
    _stays_off(dumped)
    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_subscribe", subscribes="soft")
    _refuses(conn, "raw_media", raw_video=True)
    _refuses(conn, "renderer", renderer_defined=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_affordance").fetchone()[0] == 0


def test_a_result_that_is_not_an_affordance_writes_nothing() -> None:
    original = live.check_affordance
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "soft_telemetry"
        return result

    live.check_affordance = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_affordance = original
    assert created["kind"] == "soft_telemetry"
    assert _tables(conn) == []

    def empty_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = ""
        return result

    live.check_affordance = empty_kind
    try:
        created = _store(conn)
    finally:
        live.check_affordance = original
    assert created["kind"] == ""
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "rover-1" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_affordance
    for field in (
        "stored",
        "holds_sol",
        "writes_balance",
        "routes_sol",
        "readable",
        "raw_media",
    ):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_affordance = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_affordance = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "rover-1" not in dumped
        _stays_off(dumped)


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_affordance

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_affordance = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_affordance = original

    def claimed_balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_affordance = claimed_balance
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_affordance = original

    def claimed_writes(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["writes_balance"] = True
        return result

    live.check_affordance = claimed_writes
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_affordance = original

    def claimed_routes(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["routes_sol"] = True
        return result

    live.check_affordance = claimed_routes
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_affordance = original

    def unreadable(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["readable"] = False
        return result

    live.check_affordance = unreadable
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_affordance = original

    def marked_raw(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["raw_media"] = True
        return result

    live.check_affordance = marked_raw
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_affordance = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_affordance = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [HARD]
    finally:
        live.check_affordance = original


def test_a_different_readable_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_affordance (
            object_id, affordance, channel, subscribes, readable, raw_media
        ) VALUES ('rover-1', 'telemetry_socket', 'pose', 'hard', 0, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("rover-1", "telemetry_socket", "pose", "hard", 0, 0)]
    kept = _store(conn, subscribes="ghost")
    _quiet(kept)
    assert kept["subscribes"] == "ghost"
    assert _rows(conn) == [
        GHOST,
        ("rover-1", "telemetry_socket", "pose", "hard", 0, 0),
    ]


def test_a_different_raw_media_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_affordance (
            object_id, affordance, channel, subscribes, readable, raw_media
        ) VALUES ('rover-1', 'telemetry_socket', 'pose', 'hard', 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("rover-1", "telemetry_socket", "pose", "hard", 1, 1)]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "renderer", renderer_defined=True)
    assert "live_affordance" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [HARD]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_affordance SET readable = 0",
        "DELETE FROM live_affordance",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_affordance_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_affordance(conn, "rover-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("object_id")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_affordance.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source
    assert "def render" not in source
    assert "place_object" not in source
    table = source.split("CREATE TABLE", 1)[1].split(")", 1)[0]
    assert "lamport" not in table
    assert "balance" not in table
    assert "fee" not in table
    assert "signature" not in table


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    other = _store(conn, subscribes="ghost")
    _quiet(other)
    assert other["subscribes"] == "ghost"
    repeated = _store(conn, subscribes="ghost")
    _quiet(repeated)
    assert _dump(conn) != before
    assert conn.total_changes == changes + 1
    assert _rows(conn) == [GHOST, HARD]
