from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_parcel_access as live  # noqa: E402
import sprawl_parcel_access as access  # noqa: E402


COLUMNS = [
    "user_id",
    "private",
    "admitted",
    "staff_override",
    "group_is_topology",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-parcel-access-")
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
        "user_id": "ada",
        "whitelist": ["ada", "bea"],
        "blacklist": [],
        "staff_grant": False,
        "group_member": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_parcel_access(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT user_id, private, admitted, staff_override, group_is_topology
            FROM live_parcel_access
            ORDER BY user_id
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


def test_a_private_admission_stores_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created == {
        "private": True,
        "admitted": True,
        "staff_override": False,
        "group_is_topology": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert _tables(conn) == ["live_parcel_access"]
    assert "live_parcel" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_parcel_access)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "whitelist" not in lowered
        assert "blacklist" not in lowered
        assert "url" not in lowered
        assert "grant" not in lowered
        assert "member" not in lowered
    assert _rows(conn) == [("ada", 1, 1, 0, 0)]
    assert "bea" not in _dump(conn)
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        whitelist=("ada",),
        blacklist=["ada"],
        staff_grant=True,
        group_member=True,
    )
    assert again == created
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_access").fetchone()[0] == 1


def test_a_refused_admission_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"user_id": None}),
        ("id_missing", {"user_id": ""}),
        (
            "not_whitelisted",
            {"user_id": "cy", "staff_grant": True},
        ),
        (
            "not_whitelisted",
            {"user_id": "cy", "group_member": True},
        ),
        (
            "not_whitelisted",
            {
                "user_id": "bea",
                "whitelist": ["ada"],
                "blacklist": ["bea"],
                "staff_grant": True,
                "group_member": True,
            },
        ),
        (
            "blacklisted",
            {
                "user_id": "bea",
                "whitelist": [],
                "blacklist": ["bea"],
                "staff_grant": True,
                "group_member": True,
            },
        ),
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
    _refuses(conn, "id_missing", user_id="")
    _refuses(conn, "not_whitelisted", user_id="cy", staff_grant=True, group_member=True)
    _refuses(
        conn,
        "blacklisted",
        user_id="bea",
        whitelist=[],
        blacklist=["bea"],
        staff_grant=True,
        group_member=True,
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_access").fetchone()[0] == 0


def test_a_different_privacy_or_override_leaves_the_row() -> None:
    conn = _private()
    _store(conn, whitelist=[], blacklist=["cy"])
    conn.execute(
        """
        INSERT INTO live_parcel_access (
            user_id, private, admitted, staff_override, group_is_topology
        ) VALUES ('cy', 0, 1, 1, 0)
        """
    )
    conn.execute(
        """
        INSERT INTO live_parcel_access (
            user_id, private, admitted, staff_override, group_is_topology
        ) VALUES ('bea', 0, 1, 0, 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", user_id="ada", whitelist=["ada"], blacklist=[])
    _refuses(conn, "history_rewrite", user_id="cy", whitelist=[], blacklist=[])
    _refuses(conn, "history_rewrite", user_id="bea", whitelist=[], blacklist=["cy"])
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(
        conn,
        "not_whitelisted",
        user_id="dee",
        whitelist=["ada"],
        staff_grant=True,
        group_member=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("ada", 0, 1, 0, 0),
        ("bea", 0, 1, 0, 1),
        ("cy", 0, 1, 1, 0),
    ]
    other = _store(
        conn,
        user_id="dee",
        whitelist=[],
        blacklist=[],
        staff_grant=True,
        group_member=True,
    )
    assert other["private"] is False
    assert other["admitted"] is True
    assert other["staff_override"] is False
    assert other["group_is_topology"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ("ada", 0, 1, 0, 0),
        ("bea", 0, 1, 0, 1),
        ("cy", 0, 1, 1, 0),
        ("dee", 0, 1, 0, 0),
    ]


def test_a_staff_grant_and_group_membership_do_not_admit() -> None:
    conn = _private()
    _refuses(
        conn,
        "not_whitelisted",
        user_id="cy",
        whitelist=["ada"],
        blacklist=[],
        staff_grant=True,
        group_member=True,
    )
    assert "live_parcel_access" not in _tables(conn)
    recorded = _store(
        conn,
        whitelist=["ada"],
        blacklist=["ada"],
        staff_grant=True,
        group_member=True,
    )
    assert recorded["private"] is True
    assert recorded["admitted"] is True
    assert recorded["staff_override"] is False
    assert recorded["group_is_topology"] is False
    assert recorded["stored"] is False
    assert _rows(conn) == [("ada", 1, 1, 0, 0)]
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "blacklisted",
        user_id="bea",
        whitelist=[],
        blacklist=["bea"],
        staff_grant=True,
        group_member=True,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    public = _store(
        conn,
        user_id="bea",
        whitelist=[],
        blacklist=["cy"],
        staff_grant=True,
        group_member=True,
    )
    assert public["private"] is False
    assert public["admitted"] is True
    assert public["staff_override"] is False
    assert public["group_is_topology"] is False
    assert public["stored"] is False
    assert public["holds_sol"] is False
    assert public["writes_balance"] is False
    assert public["routes_sol"] is False
    again = _store(
        conn,
        user_id="bea",
        whitelist=[],
        blacklist=[],
        staff_grant=False,
        group_member=False,
    )
    assert again == public
    assert _rows(conn) == [
        ("ada", 1, 1, 0, 0),
        ("bea", 0, 1, 0, 0),
    ]
    assert "cy" not in _dump(conn)
    kept = _rows(conn)
    for sql in (
        "UPDATE live_parcel_access SET private = 0",
        "UPDATE live_parcel_access SET staff_override = 1",
        "DELETE FROM live_parcel_access",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == kept


def test_store_parcel_access_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_parcel_access(conn, "ada", [], [])  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("parcel access")
    assert _tables(conn) == []


def test_the_store_does_not_call_solana_or_keep_the_lists() -> None:
    source = (NODE / "src" / "sprawl_live_parcel_access.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "DELETE FROM live_" not in source
    assert "import sprawl_live_parcels" not in source
    assert "sprawl_parcel_geometry" not in source
    assert "check_parcel_audio" not in source
    assert "sound_stream_url" not in source
    assert "whitelist TEXT" not in source
    assert "blacklist TEXT" not in source
    assert "staff_grant INTEGER" not in source
    assert "group_member INTEGER" not in source
