from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_scene_envelope as live  # noqa: E402
import sprawl_scene_envelope as scene  # noqa: E402


COLUMNS = [
    "object_id",
    "object_kind",
    "owner_ref",
    "pointer_open",
    "pointer_text",
    "lightweight",
]

SEAT = ("object-1", "seat", "owner-1", 1, "", 1)
LAMP = ("object-1", "lamp", "owner-1", 1, "", 1)
OTHER_OWNER = ("object-1", "seat", "owner-2", 1, "", 1)
NAMED = ("object-1", "seat", "owner-1", 0, "artifact:seat-mesh", 1)
EMPTY = ("object-1", "seat", "owner-1", 0, "", 1)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-scene-envelope-")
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
        "object_id": "object-1",
        "kind": "seat",
        "owner_ref": "owner-1",
        "position": {"x": 1, "note": "window-seat-unstored"},
        "bounds": {"min": [0, 0, 0], "label": "bound-unstored"},
        "interaction_flags": ("sit-unstored",),
        "artifact_pointer": None,
        "plugin_meaning": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_scene_envelope(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT object_id, object_kind, owner_ref,
                   pointer_open, pointer_text, lightweight
            FROM live_scene_envelope
            ORDER BY object_id, object_kind, owner_ref, pointer_open, pointer_text
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except scene.ObservationError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["kind"] == "scene_envelope"
    assert result["lightweight"] is True
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "position" not in result
    assert "bounds" not in result
    assert "interaction_flags" not in result
    assert "plugin_meaning" not in result
    assert "signature" not in result
    assert "balance" not in result


def _stays_off(dumped: str) -> None:
    assert "window-seat-unstored" not in dumped
    assert "bound-unstored" not in dumped
    assert "sit-unstored" not in dumped
    assert "plugin_meaning" not in dumped
    assert "signature" not in dumped
    assert "balance" not in dumped
    assert "lamport" not in dumped
    assert "live_portal_traversal" not in dumped
    assert "participant_positions" not in dumped


def test_an_envelope_records_the_object_and_a_repeat_does_not_write() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["object_id"] == "object-1"
    assert created["object_kind"] == "seat"
    assert created["owner_ref"] == "owner-1"
    assert created["artifact_pointer"] is None
    assert _tables(conn) == ["live_scene_envelope"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_scene_envelope)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "signature" not in lowered
        assert "position" not in lowered
        assert "bounds" not in lowered
        assert "plugin" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        position={"x": 9, "note": "moved-unstored"},
        bounds={"max": [4, 4, 4], "label": "other-bound-unstored"},
        interaction_flags=("stand-unstored",),
    )
    _quiet(again)
    assert again["object_id"] == "object-1"
    assert again["artifact_pointer"] is None
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "id_missing", object_id="")
    _refuses(conn, "id_missing", object_id=None)
    _refuses(conn, "id_missing", kind="")
    _refuses(conn, "id_missing", owner_ref=None)
    _refuses(conn, "id_missing", position=None)
    _refuses(conn, "id_missing", position="")
    _refuses(conn, "id_missing", bounds=None)
    _refuses(conn, "id_missing", interaction_flags="")
    _refuses(conn, "plugin_meaning", plugin_meaning=True)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    lamp = _store(conn, kind="lamp")
    _quiet(lamp)
    assert lamp["object_kind"] == "lamp"
    assert lamp["artifact_pointer"] is None
    owner = _store(conn, owner_ref="owner-2")
    _quiet(owner)
    assert owner["owner_ref"] == "owner-2"
    named = _store(conn, artifact_pointer="artifact:seat-mesh")
    _quiet(named)
    assert named["artifact_pointer"] == "artifact:seat-mesh"
    same_named = _store(conn, artifact_pointer="artifact:seat-mesh")
    _quiet(same_named)
    assert same_named["artifact_pointer"] == "artifact:seat-mesh"
    empty = _store(conn, artifact_pointer="")
    _quiet(empty)
    assert empty["artifact_pointer"] == ""
    assert _rows(conn) == [LAMP, EMPTY, NAMED, SEAT, OTHER_OWNER]
    dumped = _dump(conn)
    _stays_off(dumped)
    assert "moved-unstored" not in dumped
    assert "stand-unstored" not in dumped
    assert "object-1" in dumped
    assert "artifact:seat-mesh" in dumped


def test_position_bounds_and_flags_stay_off_the_row() -> None:
    conn = _private()
    created = _store(conn, artifact_pointer="artifact:seat-mesh")
    _quiet(created)
    assert "position" not in created
    assert "bounds" not in created
    assert "interaction_flags" not in created
    assert _rows(conn) == [NAMED]
    dumped = _dump(conn)
    _stays_off(dumped)


def test_a_refused_envelope_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"object_id": ""}),
        ("id_missing", {"object_id": None}),
        ("id_missing", {"kind": ""}),
        ("id_missing", {"owner_ref": None}),
        ("id_missing", {"position": None}),
        ("id_missing", {"position": ""}),
        ("id_missing", {"bounds": ""}),
        ("id_missing", {"interaction_flags": None}),
        ("plugin_meaning", {"plugin_meaning": True}),
        ("plugin_meaning", {"plugin_meaning": "yes"}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "object-1" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "plugin_meaning", plugin_meaning=True)
    _refuses(conn, "id_missing", position=None)
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_scene_envelope").fetchone()[0] == 0


def test_a_result_that_is_not_an_envelope_writes_nothing() -> None:
    original = live.check_scene_envelope
    conn = _private()

    def other_kind(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["kind"] = "movement_event"
        return result

    live.check_scene_envelope = other_kind
    try:
        created = _store(conn)
    finally:
        live.check_scene_envelope = original
    assert created["kind"] == "movement_event"
    assert _tables(conn) == []

    def other_id(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["object_id"] = 7
        return result

    live.check_scene_envelope = other_id
    try:
        created = _store(conn)
    finally:
        live.check_scene_envelope = original
    assert created["object_id"] == 7
    assert created["stored"] is False
    assert _tables(conn) == []
    assert "object-1" not in _dump(conn)


def test_a_pointer_that_is_not_text_writes_nothing() -> None:
    conn = _private()
    created = _store(conn, artifact_pointer={"mesh": "seat-unstored"})
    assert created["artifact_pointer"] == {"mesh": "seat-unstored"}
    assert created["stored"] is False
    assert created["lightweight"] is True
    assert _tables(conn) == []
    number = _store(conn, artifact_pointer=7)
    assert number["artifact_pointer"] == 7
    assert number["stored"] is False
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "seat-unstored" not in dumped
    assert "object-1" not in dumped
    _stays_off(dumped)


def test_a_flag_that_is_not_a_bool_writes_nothing() -> None:
    original = live.check_scene_envelope
    for field in ("lightweight", "stored"):
        conn = _private()

        def not_a_bool(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = "yes"
            return result

        live.check_scene_envelope = not_a_bool
        try:
            created = _store(conn)
        finally:
            live.check_scene_envelope = original
        assert created[field] == "yes"
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "object-1" not in dumped
        _stays_off(dumped)


def test_a_stored_or_balance_claim_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_scene_envelope

    def claimed_stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_scene_envelope = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_scene_envelope = original

    def claimed_balance(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["holds_sol"] = True
        return result

    live.check_scene_envelope = claimed_balance
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_scene_envelope = original

    def heavy(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["lightweight"] = False
        return result

    live.check_scene_envelope = heavy
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_scene_envelope = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_scene_envelope = claimed_stored
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [SEAT]
    finally:
        live.check_scene_envelope = original


def test_a_different_lightweight_bit_is_history_rewrite() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_scene_envelope (
            object_id, object_kind, owner_ref,
            pointer_open, pointer_text, lightweight
        ) VALUES ('object-1', 'seat', 'owner-1', 1, '', 0)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("object-1", "seat", "owner-1", 1, "", 0)]
    other = _store(conn, kind="lamp")
    _quiet(other)
    assert _rows(conn) == [
        ("object-1", "lamp", "owner-1", 1, "", 1),
        ("object-1", "seat", "owner-1", 1, "", 0),
    ]


def test_a_different_pointer_keeps_its_own_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_scene_envelope (
            object_id, object_kind, owner_ref,
            pointer_open, pointer_text, lightweight
        ) VALUES ('object-1', 'seat', 'owner-1', 0, 'artifact:older', 1)
        """
    )
    created = _store(conn, artifact_pointer="artifact:seat-mesh")
    _quiet(created)
    assert created["artifact_pointer"] == "artifact:seat-mesh"
    assert _rows(conn) == [
        ("object-1", "seat", "owner-1", 0, "artifact:older", 1),
        NAMED,
    ]
    again = _store(conn, artifact_pointer="artifact:seat-mesh")
    _quiet(again)
    assert _rows(conn) == [
        ("object-1", "seat", "owner-1", 0, "artifact:older", 1),
        NAMED,
    ]


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "plugin_meaning", plugin_meaning=True)
    assert "live_scene_envelope" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [SEAT]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_scene_envelope SET lightweight = 0",
        "DELETE FROM live_scene_envelope",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_scene_envelope_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_scene_envelope(conn, "object-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("envelope")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_scene_envelope.py").read_text(encoding="utf-8")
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
    again = _store(conn, position={"x": 3, "note": "row-unstored"})
    _quiet(again)
    assert again["object_id"] == "object-1"
    assert again["artifact_pointer"] is None
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "row-unstored" not in _dump(conn)
