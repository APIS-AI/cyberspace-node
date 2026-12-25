from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_parcel_audio as live  # noqa: E402
import sprawl_parcel_access as access  # noqa: E402


COLUMNS = [
    "source",
    "emits_to_adjacent",
    "inherits_from_adjacent",
    "occupant_hears",
    "fetched",
]

LOCAL_URL = "https://example.invalid/local"
OTHER_URL = "https://example.invalid/other"


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-parcel-audio-")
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
        "soundproofed": True,
        "occupant": True,
        "source": "voice",
        "sound_stream_url": LOCAL_URL,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_parcel_audio(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT source, emits_to_adjacent, inherits_from_adjacent,
                   occupant_hears, fetched
            FROM live_parcel_audio
            ORDER BY source
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except access.ParcelAccessError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_soundproofed_occupant_stores_one_row_and_not_the_url() -> None:
    conn = _private()
    created = _store(conn)
    assert created == {
        "source": "voice",
        "sound_stream_url": LOCAL_URL,
        "fetched": False,
        "emits_to_adjacent": False,
        "inherits_from_adjacent": False,
        "occupant_hears": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert _tables(conn) == ["live_parcel_audio"]
    assert "live_parcel_access" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_parcel_audio)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "url" not in lowered
        assert "soundproof" not in lowered
    dumped = _dump(conn)
    assert LOCAL_URL not in dumped
    assert "example.invalid" not in dumped
    before = dumped
    changes = conn.total_changes
    again = _store(
        conn,
        soundproofed=1,
        occupant=1,
        sound_stream_url=OTHER_URL,
    )
    assert again["source"] == "voice"
    assert again["sound_stream_url"] == OTHER_URL
    assert again["fetched"] is False
    assert again["emits_to_adjacent"] is False
    assert again["inherits_from_adjacent"] is False
    assert again["occupant_hears"] is True
    assert again["stored"] is False
    assert _dump(conn) == before
    assert OTHER_URL not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_audio").fetchone()[0] == 1


def test_a_refused_observation_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_source", {"source": ""}),
        ("bad_source", {"source": None}),
        ("bad_source", {"source": "music"}),
        ("bad_source", {"source": "VOICE"}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "bad_source", source="music", sound_stream_url=OTHER_URL)
    _refuses(conn, "bad_source", source="")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert OTHER_URL not in _dump(conn)
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_audio").fetchone()[0] == 0


def test_a_different_bleed_or_hearing_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    conn.execute(
        """
        INSERT INTO live_parcel_audio (
            source, emits_to_adjacent, inherits_from_adjacent,
            occupant_hears, fetched
        ) VALUES ('stream', 1, 0, 0, 0)
        """
    )
    conn.execute(
        """
        INSERT INTO live_parcel_audio (
            source, emits_to_adjacent, inherits_from_adjacent,
            occupant_hears, fetched
        ) VALUES ('user_sound', 0, 0, 1, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", soundproofed=False, occupant=True, source="voice")
    _refuses(conn, "history_rewrite", soundproofed=True, occupant=False, source="voice")
    _refuses(
        conn,
        "history_rewrite",
        soundproofed=False,
        occupant=False,
        source="stream",
        sound_stream_url=None,
    )
    _refuses(
        conn,
        "history_rewrite",
        soundproofed=True,
        occupant=True,
        source="user_sound",
    )
    _refuses(conn, "holds_sol", source="parcel_local", holds_sol=True)
    _refuses(conn, "bad_source", source="music")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("stream", 1, 0, 0, 0),
        ("user_sound", 0, 0, 1, 1),
        ("voice", 0, 0, 1, 0),
    ]
    other = _store(
        conn,
        soundproofed=False,
        occupant=True,
        source="parcel_local",
        sound_stream_url=None,
    )
    assert other["source"] == "parcel_local"
    assert other["sound_stream_url"] is None
    assert other["fetched"] is False
    assert other["emits_to_adjacent"] is True
    assert other["inherits_from_adjacent"] is True
    assert other["occupant_hears"] is True
    assert other["stored"] is False
    assert _rows(conn) == [
        ("parcel_local", 1, 1, 1, 0),
        ("stream", 1, 0, 0, 0),
        ("user_sound", 0, 0, 1, 1),
        ("voice", 0, 0, 1, 0),
    ]


def test_an_open_source_emits_and_a_non_occupant_does_not_hear() -> None:
    conn = _private()
    _refuses(conn, "bad_source", source="music", sound_stream_url=LOCAL_URL)
    assert "live_parcel_audio" not in _tables(conn)
    quiet = _store(conn)
    assert quiet["emits_to_adjacent"] is False
    assert quiet["inherits_from_adjacent"] is False
    assert quiet["occupant_hears"] is True
    assert quiet["fetched"] is False
    assert quiet["stored"] is False
    assert LOCAL_URL not in _dump(conn)
    outside = _store(
        conn,
        soundproofed=False,
        occupant=False,
        source="stream",
        sound_stream_url=OTHER_URL,
    )
    assert outside["emits_to_adjacent"] is True
    assert outside["inherits_from_adjacent"] is True
    assert outside["occupant_hears"] is False
    assert outside["fetched"] is False
    assert outside["sound_stream_url"] == OTHER_URL
    assert outside["stored"] is False
    assert outside["holds_sol"] is False
    assert outside["writes_balance"] is False
    assert outside["routes_sol"] is False
    assert OTHER_URL not in _dump(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        soundproofed=False,
        occupant=False,
        source="stream",
        sound_stream_url=None,
    )
    assert again["sound_stream_url"] is None
    assert again["emits_to_adjacent"] is True
    assert again["occupant_hears"] is False
    assert again["fetched"] is False
    assert _dump(conn) == before
    assert conn.total_changes == changes
    local = _store(
        conn,
        soundproofed=True,
        occupant=True,
        source="user_sound",
        sound_stream_url=None,
    )
    assert local["emits_to_adjacent"] is False
    assert local["inherits_from_adjacent"] is False
    assert local["occupant_hears"] is True
    assert local["fetched"] is False
    heard = _store(
        conn,
        soundproofed=False,
        occupant=True,
        source="parcel_local",
        sound_stream_url=LOCAL_URL,
    )
    assert heard["emits_to_adjacent"] is True
    assert heard["inherits_from_adjacent"] is True
    assert heard["occupant_hears"] is True
    assert heard["fetched"] is False
    assert LOCAL_URL not in _dump(conn)
    assert _rows(conn) == [
        ("parcel_local", 1, 1, 1, 0),
        ("stream", 1, 1, 0, 0),
        ("user_sound", 0, 0, 1, 0),
        ("voice", 0, 0, 1, 0),
    ]
    kept = _rows(conn)
    for sql in (
        "UPDATE live_parcel_audio SET occupant_hears = 0",
        "UPDATE live_parcel_audio SET fetched = 1",
        "DELETE FROM live_parcel_audio",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == kept


def test_store_parcel_audio_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_parcel_audio(conn, True, True, "voice")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("parcel audio")
    assert _tables(conn) == []


def test_the_store_does_not_fetch_the_url_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_parcel_audio.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "import sprawl_live_parcel_access" not in source
    assert "check_parcel_access" not in source
    assert "sprawl_parcel_geometry" not in source
    assert "sound_stream_url TEXT" not in source
    assert "whitelist" not in source
    assert "blacklist" not in source
