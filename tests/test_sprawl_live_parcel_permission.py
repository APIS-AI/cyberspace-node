from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_parcel_permission as live  # noqa: E402
import sprawl_parcel_permission as perms  # noqa: E402


COLUMNS = [
    "action",
    "permission_key",
    "merged",
]

_TITLES = {
    "actor_is_owner": True,
    "actor_is_group_owner": True,
    "actor_is_node_owner": True,
    "has_group_admin": True,
    "has_room_edit": True,
}


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-parcel-permission-")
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
        "action": "build",
        "role_keys": ["parcel.build"],
        "direct_user_grant": False,
        "actor_is_owner": False,
        "actor_is_group_owner": False,
        "actor_is_node_owner": False,
        "has_room_edit": False,
        "has_group_admin": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_parcel_permission(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT action, permission_key, merged
            FROM live_parcel_permission
            ORDER BY action
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except perms.ParcelPermissionError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_build_observation_stores_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created == {
        "action": "build",
        "key": "parcel.build",
        "merged": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert _tables(conn) == ["live_parcel_permission"]
    assert "live_parcel" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_parcel_permission)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "owner" not in lowered
        assert "grant" not in lowered
        assert "admin" not in lowered
        assert "room" not in lowered
    assert _rows(conn) == [("build", "parcel.build", 0)]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        role_keys={"parcel.build", "parcel.delete"},
        **_TITLES,
    )
    assert again == created
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "parcel.delete" not in before
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_permission").fetchone()[0] == 1


def test_a_refused_permission_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_action", {"action": ""}),
        ("bad_action", {"action": "drop"}),
        ("bad_action", {"action": None}),
        ("direct_grant", {"direct_user_grant": True}),
        ("missing_key", {"role_keys": []}),
        ("missing_key", {"role_keys": ["parcel.delete"]}),
        ("missing_key", {"role_keys": "parcel.build"}),
        ("missing_key", {"role_keys": None}),
        (
            "missing_key",
            {
                "action": "return_object_to_owner",
                "role_keys": [],
                **_TITLES,
            },
        ),
        (
            "missing_key",
            {
                "action": "delete",
                "role_keys": ["parcel.build"],
                **_TITLES,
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
    _refuses(conn, "direct_grant", direct_user_grant=True)
    _refuses(conn, "missing_key", role_keys=[], **_TITLES)
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "bad_action", action="unknown")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_parcel_permission").fetchone()[0] == 0


def test_a_different_key_or_a_merged_flag_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    conn.execute(
        """
        INSERT INTO live_parcel_permission (action, permission_key, merged)
        VALUES ('reshape', 'parcel.build', 0)
        """
    )
    conn.execute(
        """
        INSERT INTO live_parcel_permission (action, permission_key, merged)
        VALUES ('delete', 'parcel.delete', 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite", action="reshape", role_keys=["parcel.reshape"])
    _refuses(conn, "history_rewrite", action="delete", role_keys=["parcel.delete"])
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "direct_grant", direct_user_grant=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("build", "parcel.build", 0),
        ("delete", "parcel.delete", 1),
        ("reshape", "parcel.build", 0),
    ]
    other = _store(
        conn,
        action="place_object",
        role_keys=["parcel.place_object"],
        **_TITLES,
    )
    assert other["action"] == "place_object"
    assert other["key"] == "parcel.place_object"
    assert other["merged"] is False
    assert other["stored"] is False
    assert _rows(conn) == [
        ("build", "parcel.build", 0),
        ("delete", "parcel.delete", 1),
        ("place_object", "parcel.place_object", 0),
        ("reshape", "parcel.build", 0),
    ]


def test_the_keys_stay_separate_and_titles_do_not_supply_one() -> None:
    conn = _private()
    _refuses(
        conn,
        "missing_key",
        action="return_object_to_owner",
        role_keys=[],
        **_TITLES,
    )
    assert "live_parcel_permission" not in _tables(conn)
    recorded = _store(
        conn,
        role_keys=("parcel.build", "parcel.delete"),
        **_TITLES,
    )
    assert recorded["key"] == "parcel.build"
    assert recorded["merged"] is False
    assert recorded["stored"] is False
    assert _rows(conn) == [("build", "parcel.build", 0)]
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "missing_key",
        action="delete",
        role_keys=["parcel.build"],
        **_TITLES,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    returned = _store(
        conn,
        action="return_object_to_owner",
        role_keys=frozenset({"parcel.return_object_to_owner"}),
        **_TITLES,
    )
    assert returned["key"] == "parcel.return_object_to_owner"
    assert returned["merged"] is False
    assert returned["stored"] is False
    assert returned["holds_sol"] is False
    assert returned["writes_balance"] is False
    assert returned["routes_sol"] is False
    again = _store(
        conn,
        action="return_object_to_owner",
        role_keys=["parcel.return_object_to_owner", "parcel.build"],
    )
    assert again == returned
    assert _rows(conn) == [
        ("build", "parcel.build", 0),
        ("return_object_to_owner", "parcel.return_object_to_owner", 0),
    ]
    assert "parcel.delete" not in _dump(conn)
    kept = _rows(conn)
    for sql in (
        "UPDATE live_parcel_permission SET permission_key = 'parcel.delete'",
        "UPDATE live_parcel_permission SET merged = 1",
        "DELETE FROM live_parcel_permission",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == kept


def test_store_parcel_permission_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_parcel_permission(  # type: ignore[misc]
            conn,
            "build",
            ["parcel.build"],
        )
    except TypeError:
        pass
    else:
        raise AssertionError("parcel permission")
    assert _tables(conn) == []


def test_the_store_does_not_call_solana_or_keep_a_role_list() -> None:
    source = (NODE / "src" / "sprawl_live_parcel_permission.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "DELETE FROM live_" not in source
    assert "import sprawl_live_parcels" not in source
    assert "sprawl_parcel_geometry" not in source
    assert "_ACTION_KEYS" not in source
    assert "parcel.build" not in source
    assert "permission_key: str" not in source
    assert "merged: bool" not in source
