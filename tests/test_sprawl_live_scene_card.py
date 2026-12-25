from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scene_card as live  # noqa: E402
import sprawl_scene_card as cards  # noqa: E402


COLUMNS = [
    "card",
    "count",
    "changed_count",
    "compact",
]

_NAMES = (
    "world",
    "current_room",
    "participants",
    "portals",
    "scene_objects",
    "movement_state",
)

WORLD = ("world", 1, 1, 1)
LONGER = ("world", 1, 2, 1)
PEOPLE = ("participants", 3, 3, 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-scene-card-")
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
        "card": "world",
        "count": 1,
        "summary": "one compact room",
        "changed": ["door-unstored"],
        "raw_dump": False,
        "heartbeat_flood": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_scene_card(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT card, count, changed_count, compact
            FROM live_scene_card
            ORDER BY card, count, changed_count
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except cards.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "scene_card"
    assert result["compact"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "summary" not in result
    assert "changed" not in result
    assert "raw_dump" not in result
    assert "heartbeat_flood" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "door-unstored" not in dumped
    assert "one compact room" not in dumped
    assert "raw_dump" not in dumped
    assert "heartbeat_flood" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_scene_envelope" not in dumped
    assert "participant_positions" not in dumped


def test_a_card_records_the_surface_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["card"] == "world"
    assert created["count"] == 1
    assert created["changed_count"] == 1
    assert _tables(conn) == ["live_scene_card"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_scene_card)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "summary" not in lowered
        assert "changed" not in lowered or lowered == "changed_count"
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        summary="another compact line",
        changed=["other-door-unstored"],
    )
    _quiet(again)
    assert again["card"] == "world"
    assert again["count"] == 1
    assert again["changed_count"] == 1
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "bad_card", card="inventory")
    _refuses(conn, "bad_card", card="")
    _refuses(conn, "bad_card", card=None)
    _refuses(conn, "bad_count", count=-1)
    _refuses(conn, "bad_count", count=True)
    _refuses(conn, "bad_count", count=1.0)
    _refuses(conn, "bad_summary", summary="")
    _refuses(conn, "bad_summary", summary="   ")
    _refuses(conn, "bad_summary", summary="x" * 241)
    _refuses(conn, "unrelated", summary="shows a balance")
    _refuses(conn, "bad_changed", changed=None)
    _refuses(conn, "bad_changed", changed=("door",))
    _refuses(conn, "raw_dump", raw_dump=True)
    _refuses(conn, "heartbeat_flood", heartbeat_flood=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    for name in _NAMES:
        quiet = _store(conn, card=name, count=0, summary="nothing new", changed=[])
        _quiet(quiet)
        assert quiet["card"] == name
        assert quiet["count"] == 0
        assert quiet["changed_count"] == 0
    longer = _store(conn, changed=["a-unstored", "b-unstored"])
    _quiet(longer)
    assert longer["card"] == "world"
    assert longer["count"] == 1
    assert longer["changed_count"] == 2
    people = _store(
        conn,
        card="participants",
        count=3,
        summary="three people",
        changed=["mina", "kip", "ada"],
    )
    _quiet(people)
    assert people["card"] == "participants"
    assert people["count"] == 3
    assert people["changed_count"] == 3
    edge = _store(conn, card="portals", count=4, summary="x" * 240, changed=[])
    _quiet(edge)
    assert edge["card"] == "portals"
    assert edge["count"] == 4
    assert edge["changed_count"] == 0
    assert _rows(conn) == [
        ("current_room", 0, 0, 1),
        ("movement_state", 0, 0, 1),
        ("participants", 0, 0, 1),
        PEOPLE,
        ("portals", 0, 0, 1),
        ("portals", 4, 0, 1),
        ("scene_objects", 0, 0, 1),
        ("world", 0, 0, 1),
        WORLD,
        LONGER,
    ]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "another compact line" not in dumped
    assert "other-door-unstored" not in dumped
    assert "a-unstored" not in dumped
    assert "three people" not in dumped
    assert "world" in dumped
    assert "participants" in dumped


def test_summary_and_changed_items_stay_off_the_row() -> None:
    conn = _private()
    created = _store(conn, summary="one compact room", changed=["door-unstored"])
    _quiet(created)
    assert "summary" not in created
    assert "changed" not in created
    assert _rows(conn) == [WORLD]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_refused_card_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_card", {"card": "inventory"}),
        ("bad_card", {"card": ""}),
        ("bad_card", {"card": "World"}),
        ("bad_card", {"card": None}),
        ("bad_card", {"card": 1}),
        ("bad_count", {"count": -1}),
        ("bad_count", {"count": True}),
        ("bad_count", {"count": 1.0}),
        ("bad_count", {"count": "1"}),
        ("bad_count", {"count": None}),
        ("bad_summary", {"summary": ""}),
        ("bad_summary", {"summary": "   "}),
        ("bad_summary", {"summary": None}),
        ("bad_summary", {"summary": 12}),
        ("bad_summary", {"summary": "x" * 241}),
        ("unrelated", {"summary": "shows a balance"}),
        ("unrelated", {"summary": "Balance due"}),
        ("bad_changed", {"changed": None}),
        ("bad_changed", {"changed": ("door",)}),
        ("bad_changed", {"changed": "door"}),
        ("bad_changed", {"changed": {"door": 1}}),
        ("raw_dump", {"raw_dump": True}),
        ("heartbeat_flood", {"heartbeat_flood": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "world" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "raw_dump", raw_dump=True)
    _refuses(conn, "bad_summary", summary="")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_scene_card").fetchone()[0] == 0


def test_a_result_that_is_not_a_card_writes_nothing() -> None:
    original = live.check_scene_card
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "scene_envelope"
        return result

    live.check_scene_card = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_scene_card = original
    assert created["kind"] == "scene_envelope"
    assert _tables(conn) == []

    def other_card(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["card"] = 7
        return result

    live.check_scene_card = other_card
    try:
        created = _store(conn)
    finally:
        live.check_scene_card = original
    assert created["card"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []

    def other_count(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["count"] = 1.0
        return result

    live.check_scene_card = other_count
    try:
        created = _store(conn)
    finally:
        live.check_scene_card = original
    assert created["count"] == 1.0
    assert created["stored"] is False
    assert _tables(conn) == []

    def other_changed(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["changed_count"] = "1"
        return result

    live.check_scene_card = other_changed
    try:
        created = _store(conn)
    finally:
        live.check_scene_card = original
    assert created["changed_count"] == "1"
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "world" not in _dump(conn)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_scene_card
    for field in ("compact", "stored"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_scene_card = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_scene_card = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "world" not in dumped
        _stays_off(dumped)


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_scene_card

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_scene_card = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_scene_card = original

    def claimed_balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_scene_card = claimed_balance
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_scene_card = original

    def loose(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["compact"] = False
        return result

    live.check_scene_card = loose
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_scene_card = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_scene_card = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [WORLD]
    finally:
        live.check_scene_card = original


def test_a_different_compact_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_scene_card (
            card, count, changed_count, compact
        ) VALUES ('world', 1, 1, 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("world", 1, 1, 0)]
    other = _store(conn, card="participants", count=3, changed=["a", "b", "c"])
    _quiet(other)
    assert _rows(conn) == [
        PEOPLE,
        ("world", 1, 1, 0),
    ]


def test_a_different_count_keeps_its_own_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_scene_card (
            card, count, changed_count, compact
        ) VALUES ('world', 9, 1, 1)
        """
    )
    created = _store(conn)
    _quiet(created)
    assert created["count"] == 1
    assert created["changed_count"] == 1
    assert _rows(conn) == [
        WORLD,
        ("world", 9, 1, 1),
    ]
    again = _store(conn, summary="still the same card")
    _quiet(again)
    assert _rows(conn) == [
        WORLD,
        ("world", 9, 1, 1),
    ]
    assert "still the same card" not in _dump(conn)


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "raw_dump", raw_dump=True)
    assert "live_scene_card" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [WORLD]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_scene_card SET compact = 0",
        "DELETE FROM live_scene_card",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_scene_card_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_scene_card(conn, "world")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("card")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_scene_card.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "sprawl_node_runtime" not in source
    assert "participant_positions" not in source


def test_a_repeat_matches_when_the_connection_returns_rows() -> None:
    conn = _private()
    conn.row_factory = sqlite3.Row
    created = _store(conn)
    _quiet(created)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, summary="row compact line", changed=["row-unstored"])
    _quiet(again)
    assert again["card"] == "world"
    assert again["count"] == 1
    assert again["changed_count"] == 1
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "row-unstored" not in _dump(conn)
    assert "row compact line" not in _dump(conn)
