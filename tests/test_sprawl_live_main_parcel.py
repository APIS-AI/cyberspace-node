from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_main_parcel as live  # noqa: E402
import sprawl_live_parcels as parcels  # noqa: E402
import sprawl_main_parcel as main_parcel  # noqa: E402


COLUMNS = [
    "node_id",
    "main_parcel_id",
    "action",
    "would_delete",
    "parcel_id",
    "trusts_node_claim",
    "directory_listing_eligible",
    "listing_decided",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-main-parcel-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _parcels() -> list[dict[str, object]]:
    return [
        {"parcel_id": "parcel-main", "is_main": True},
        {"parcel_id": "parcel-side", "is_main": False},
    ]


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
        "node_id": "node-1",
        "parcels": _parcels(),
        "action": "comply",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_main_parcel(conn, **body)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT node_id, main_parcel_id, action, would_delete, parcel_id,
                   trusts_node_claim, directory_listing_eligible, listing_decided
            FROM live_main_parcel
            ORDER BY node_id
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except main_parcel.MainParcelError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_comply_observation_stores_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created == {
        "node_id": "node-1",
        "action": "comply",
        "main_parcel_id": "parcel-main",
        "would_delete": False,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
        "trusts_node_claim": False,
        "directory_listing_eligible": False,
        "listing_decided": False,
    }
    assert "parcel_id" not in created
    assert _tables(conn) == ["live_main_parcel"]
    assert "live_parcel" not in _tables(conn)
    assert "live_parcel_cell" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_main_parcel)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _rows(conn) == [
        ("node-1", "parcel-main", "comply", 0, None, 0, 0, 0),
    ]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn, parcels=[{"parcel_id": "parcel-main", "is_main": True}])
    assert again == created
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_main_parcel").fetchone()[0] == 1


def test_a_refused_main_parcel_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"node_id": ""}),
        ("id_missing", {"node_id": None}),
        ("id_missing", {"parcels": [{"parcel_id": "", "is_main": True}]}),
        ("id_missing", {"parcels": None}),
        ("main_missing", {"parcels": []}),
        (
            "main_missing",
            {"parcels": [{"parcel_id": "parcel-side", "is_main": False}]},
        ),
        (
            "main_duplicate",
            {
                "parcels": [
                    {"parcel_id": "parcel-a", "is_main": True},
                    {"parcel_id": "parcel-b", "is_main": True},
                ]
            },
        ),
        (
            "main_protected",
            {
                "parcels": [{"parcel_id": "parcel-main", "is_main": True}],
                "action": "delete",
            },
        ),
        (
            "main_protected",
            {
                "parcels": [
                    {"parcel_id": "parcel-main", "is_main": True, "delete": True},
                    {"parcel_id": "parcel-side", "is_main": False},
                ],
                "action": "delete",
            },
        ),
        ("bad_action", {"action": "drop"}),
        (
            "bad_action",
            {
                "parcels": [
                    {"parcel_id": "parcel-main", "is_main": True},
                    {"parcel_id": "parcel-a", "is_main": False},
                    {"parcel_id": "parcel-b", "is_main": False},
                ],
                "action": "delete",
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
    _refuses(conn, "main_protected", action="delete", parcels=[
        {"parcel_id": "parcel-main", "is_main": True},
    ])
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "main_missing", parcels=[])
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_main_parcel").fetchone()[0] == 0


def test_a_different_record_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "history_rewrite",
        parcels=[{"parcel_id": "parcel-other", "is_main": True}],
    )
    _refuses(
        conn,
        "history_rewrite",
        action="delete",
        parcels=[
            {"parcel_id": "parcel-main", "is_main": True},
            {"parcel_id": "parcel-side", "is_main": False, "delete": True},
        ],
    )
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("node-1", "parcel-main", "comply", 0, None, 0, 0, 0),
    ]
    other = _store(
        conn,
        node_id="node-2",
        action="delete",
        parcels=[
            {"parcel_id": "parcel-main", "is_main": True},
            {"parcel_id": "parcel-side", "is_main": False},
        ],
    )
    assert other["node_id"] == "node-2"
    assert other["main_parcel_id"] == "parcel-main"
    assert other["would_delete"] is True
    assert other["parcel_id"] == "parcel-side"
    assert other["directory_listing_eligible"] is False
    assert _rows(conn) == [
        ("node-1", "parcel-main", "comply", 0, None, 0, 0, 0),
        ("node-2", "parcel-main", "delete", 1, "parcel-side", 0, 0, 0),
    ]


def test_the_main_parcel_stays_and_a_side_delete_does_not_remove_it() -> None:
    conn = _private()
    parcels.seed_parcel(
        conn,
        parcel_id="parcel-main",
        cells=[[0, 0, 0]],
        minimum_plot_size=1,
        max_extent_x=8,
        max_extent_y=8,
        max_extent_z=8,
    )
    occupied = conn.execute(
        "SELECT parcel_id, is_main FROM live_parcel ORDER BY parcel_id"
    ).fetchall()
    cells = conn.execute(
        "SELECT parcel_id, x, y, z FROM live_parcel_cell ORDER BY parcel_id, x, y, z"
    ).fetchall()
    _refuses(
        conn,
        "main_protected",
        parcels=[{"parcel_id": "parcel-main", "is_main": True}],
        action="delete",
    )
    assert "live_main_parcel" not in _tables(conn)
    recorded = _store(conn)
    assert recorded["main_parcel_id"] == "parcel-main"
    assert recorded["would_delete"] is False
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(
        conn,
        "main_protected",
        parcels=[
            {"parcel_id": "parcel-main", "is_main": True, "delete": True},
            {"parcel_id": "parcel-side", "is_main": False},
        ],
        action="delete",
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    side = _store(
        conn,
        node_id="node-gone",
        action="delete",
        parcels=[
            {"parcel_id": "parcel-main", "is_main": True},
            {"parcel_id": "parcel-side", "is_main": False, "delete": True},
        ],
    )
    assert side["would_delete"] is True
    assert side["parcel_id"] == "parcel-side"
    assert side["main_parcel_id"] == "parcel-main"
    assert side["stored"] is False
    assert side["trusts_node_claim"] is False
    assert side["directory_listing_eligible"] is False
    assert side["listing_decided"] is False
    again = _store(
        conn,
        node_id="node-gone",
        action="delete",
        parcels=[
            {"parcel_id": "parcel-main", "is_main": True},
            {"parcel_id": "parcel-side", "is_main": False, "delete": True},
        ],
    )
    assert again == side
    _refuses(
        conn,
        "history_rewrite",
        node_id="node-gone",
        action="delete",
        parcels=[
            {"parcel_id": "parcel-main", "is_main": True},
            {"parcel_id": "parcel-other", "is_main": False, "delete": True},
        ],
    )
    assert conn.execute(
        "SELECT parcel_id, is_main FROM live_parcel ORDER BY parcel_id"
    ).fetchall() == occupied
    assert conn.execute(
        """
        SELECT parcel_id, x, y, z FROM live_parcel_cell
        ORDER BY parcel_id, x, y, z
        """
    ).fetchall() == cells
    assert _rows(conn)[0] == ("node-1", "parcel-main", "comply", 0, None, 0, 0, 0)
    kept = _rows(conn)
    for sql in (
        "UPDATE live_main_parcel SET main_parcel_id = 'parcel-other'",
        "UPDATE live_main_parcel SET would_delete = 1",
        "UPDATE live_main_parcel SET directory_listing_eligible = 1",
        "DELETE FROM live_main_parcel",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == kept


def test_a_node_claim_is_not_directory_eligibility() -> None:
    conn = _private()
    recorded = _store(conn)
    assert recorded["trusts_node_claim"] is False
    assert recorded["directory_listing_eligible"] is False
    assert recorded["listing_decided"] is False
    row = _rows(conn)[0]
    assert row[5:] == (0, 0, 0)
    source = (NODE / "src" / "sprawl_live_main_parcel.py").read_text(encoding="utf-8")
    assert "trusts_node_claim: bool" not in source
    assert "directory_listing_eligible: bool" not in source


def test_store_main_parcel_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_main_parcel(  # type: ignore[misc]
            conn,
            "node-1",
            _parcels(),
            "comply",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("main parcel")
    assert _tables(conn) == []


def test_the_store_does_not_call_solana_or_delete_a_parcel() -> None:
    source = (NODE / "src" / "sprawl_live_main_parcel.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "live_parcel" not in source
    assert "DELETE FROM live_" not in source
    assert "import sprawl_live_parcels" not in source
    assert "sprawl_parcel_geometry" not in source
