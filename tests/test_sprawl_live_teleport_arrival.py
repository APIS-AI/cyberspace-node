from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_teleport_arrival as live  # noqa: E402
import sprawl_teleport_arrival as arrival  # noqa: E402


COLUMNS = [
    "scope",
    "scope_id",
    "revision",
    "arrival_text",
    "media_type",
    "graphic",
    "graphic_size",
]
GRAPHIC = b"GIF89a-card"
MEDIA = "image/gif"
TEXT = "Welcome in"


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-teleport-card-")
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
        "scope": "parcel",
        "scope_id": "parcel-gate",
        "arrival_text": TEXT,
        "graphic": GRAPHIC,
        "media_type": MEDIA,
        "role_keys": ["parcel.manage_teleport"],
    }
    body.update(overrides)
    return live.store_teleport_card(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT scope, scope_id, revision, arrival_text, media_type, graphic, graphic_size
            FROM live_teleport_card
            ORDER BY scope, scope_id, revision
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except arrival.ArrivalError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["stored"] is False
    assert result["moves_landing"] is False
    assert result["core_renders_graphic"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False


def test_a_card_stores_text_and_a_later_edit_appends() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["arrival_text"] == TEXT
    assert created["graphic"] == GRAPHIC
    assert _tables(conn) == ["live_teleport_card"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_teleport_card)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    _quiet(again)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    _refuses(conn, "missing_key", role_keys=[])
    _refuses(conn, "missing_key", role_keys=[], actor_is_owner=True, has_room_edit=True)
    _refuses(conn, "text_too_long", arrival_text="x" * (arrival.TEXT_LIMIT + 1))
    _refuses(conn, "graphic_too_large", graphic=b"g" * (arrival.GRAPHIC_LIMIT + 1))
    _refuses(conn, "bad_media", media_type="video/mp4")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "moves_landing", moves_landing=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    edited = _store(conn, arrival_text="Step through")
    _quiet(edited)
    assert edited["arrival_text"] == "Step through"
    room = _store(
        conn,
        scope="room",
        scope_id="room-hall",
        permissions=["room.edit"],
        role_keys=None,
        arrival_text="Hall",
        graphic=b"RIFF-webp",
        media_type="image/webp",
    )
    _quiet(room)
    assert _rows(conn) == [
        ("parcel", "parcel-gate", 1, TEXT, MEDIA, GRAPHIC, len(GRAPHIC)),
        ("parcel", "parcel-gate", 2, "Step through", MEDIA, GRAPHIC, len(GRAPHIC)),
        ("room", "room-hall", 1, "Hall", "image/webp", b"RIFF-webp", len(b"RIFF-webp")),
    ]
    dumped = _dump(conn)
    assert "parcel.manage_teleport" not in dumped
    assert "room.edit" not in dumped


def test_a_refused_card_writes_nothing() -> None:
    conn = _private()
    _refuses(conn, "missing_key", role_keys=["room.edit"])
    _refuses(conn, "direct_grant", direct_user_grant=True)
    _refuses(conn, "bad_media", media_type="image/jpeg")
    _refuses(
        conn,
        "missing_permission",
        scope="room",
        scope_id="room-hall",
        permissions=["parcel.manage_teleport"],
        role_keys=None,
    )
    assert _tables(conn) == []


def test_fetch_uses_the_latest_card_and_the_toggles() -> None:
    conn = _private()
    _store(conn)
    _store(conn, arrival_text="Step through")
    simple = live.fetch_teleport_card(
        conn,
        scope="parcel",
        scope_id="parcel-gate",
        kind="directory",
        phase="teleporting",
        audience="core",
    )
    assert simple["fetched"] is False
    assert simple["arrival_text"] is None
    assert simple["image_url"] is None
    assert "graphic" not in simple
    assert GRAPHIC not in repr(simple).encode()
    assert arrival.core_teleport_text(simple) is None

    class _Guard:
        def __init__(self) -> None:
            self.reads = 0

        def execute(self, sql: str, params: object = ()) -> object:
            if "FROM live_teleport_card" in sql:
                self.reads += 1
            return conn.execute(sql, params)

    guard = _Guard()
    unread = live.fetch_teleport_card(
        guard,  # type: ignore[arg-type]
        scope="parcel",
        scope_id="parcel-gate",
        kind="directory",
        phase="teleporting",
        audience="core",
    )
    assert guard.reads == 0
    assert unread["image_url"] is None
    assert unread["arrival_text"] is None
    changes = conn.total_changes
    core = live.fetch_teleport_card(
        conn,
        scope="parcel",
        scope_id="parcel-gate",
        kind="home",
        phase="teleporting",
        audience="core",
        fetch_text=True,
        fetch_graphic=True,
    )
    assert core["arrival_text"] == "Step through"
    assert core["graphic_withheld"] is True
    assert "graphic" not in core
    assert arrival.core_teleport_text(core) == "Step through"
    plugin = live.fetch_teleport_card(
        conn,
        scope="parcel",
        scope_id="parcel-gate",
        kind="cross_node",
        phase="teleporting",
        audience="plugin",
        fetch_graphic=True,
    )
    assert plugin["image_url"] == "/teleport-notice/parcel/parcel-gate"
    assert "graphic" not in plugin
    assert GRAPHIC not in repr(plugin).encode()
    assert arrival.plugin_teleport_payload(plugin)["image_url"] == plugin["image_url"]
    approach = live.fetch_teleport_card(
        conn,
        scope="parcel",
        scope_id="parcel-gate",
        kind="portal",
        phase="approach",
        audience="plugin",
        approaching=True,
        portal_id="portal-west",
        fetch_text=True,
        fetch_graphic=True,
    )
    assert approach["cached"] is True
    assert approach["displayed"] is False
    assert approach["cache_key"] == "parcel:parcel-gate"
    core_approach = live.fetch_teleport_card(
        conn,
        scope="parcel",
        scope_id="parcel-gate",
        kind="portal",
        phase="approach",
        audience="core",
        approaching=True,
        portal_id="portal-west",
        fetch_text=True,
    )
    assert "graphic" not in core_approach
    assert arrival.core_teleport_text(core_approach) is None
    missing = live.fetch_teleport_card(
        conn,
        scope="room",
        scope_id="room-empty",
        kind="parcel",
        phase="teleporting",
        audience="core",
        fetch_text=True,
    )
    assert missing["arrival_text"] is None
    assert conn.total_changes == changes


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "missing_key", role_keys=[])
    assert "live_teleport_card" not in _tables(conn)
    _store(conn)
    saved = _rows(conn)
    for sql in (
        "UPDATE live_teleport_card SET arrival_text = 'nope'",
        "DELETE FROM live_teleport_card",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_teleport_card_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_teleport_card(conn, "parcel")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("card")
    assert _tables(conn) == []


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_teleport_arrival.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
