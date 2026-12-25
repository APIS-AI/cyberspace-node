from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_provenance_root as live  # noqa: E402
import sprawl_provenance_root as root  # noqa: E402


COLUMNS = [
    "asset_class",
    "asset_id",
    "root_event_id",
    "root_type",
    "destroyed",
    "root_kept",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-provenance-root-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "asset_class": "item_instance",
        "asset_id": "asset-1",
        "root_event_id": "evt-root-1",
        "root_type": "minted",
        "destroyed": False,
        "root_kept": True,
        "computes_split": False,
    }
    body.update(overrides)
    return live.store_provenance_root(conn, **body)


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT asset_class, asset_id, root_event_id, root_type,
                   destroyed, root_kept
            FROM live_provenance_root
            ORDER BY asset_class, asset_id
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except root.ProvenanceRootError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_a_root_stores_one_row_and_not_a_balance() -> None:
    conn = _private()
    created = _store(conn)
    assert created == {
        "kind": "provenance_root",
        "event": "provenance.root_created",
        "asset_class": "item_instance",
        "asset_id": "asset-1",
        "root_event_id": "evt-root-1",
        "root_type": "minted",
        "one_root": True,
        "readable": True,
        "stored": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert _tables(conn) == ["live_provenance_root"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_provenance_root)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
    assert _rows(conn) == [
        ("item_instance", "asset-1", "evt-root-1", "minted", 0, 1),
    ]
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(conn)
    assert again == created
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_provenance_root").fetchone()[0] == 1


def test_a_refused_root_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("bad_asset", {"asset_class": "definition"}),
        ("id_missing", {"asset_id": ""}),
        ("id_missing", {"root_event_id": ""}),
        ("bad_root", {"root_type": "transferred"}),
        ("root_erased", {"destroyed": True, "root_kept": False}),
        ("sol_split", {"computes_split": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "sol_split", computes_split=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_provenance_root").fetchone()[0] == 0


def test_each_root_type_stores_its_asset() -> None:
    conn = _private()
    kinds = (
        ("minted", "item_instance"),
        ("crafted", "item_instance"),
        ("imported", "item_instance"),
        ("bridge_unwrapped", "item_instance"),
        ("attached_good_issued", "attached_good"),
    )
    for root_type, asset_class in kinds:
        stored = _store(
            conn,
            asset_class=asset_class,
            asset_id="asset-" + root_type,
            root_event_id="evt-" + root_type,
            root_type=root_type,
        )
        assert stored["root_type"] == root_type
        assert stored["asset_class"] == asset_class
        assert stored["one_root"] is True
        assert stored["routes_sol"] is False
        assert stored["holds_sol"] is False
        assert stored["writes_balance"] is False
    assert len(_rows(conn)) == 5


def test_a_second_root_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "second_root", root_event_id="evt-other", root_type="imported")
    _refuses(conn, "sol_split", computes_split=True)
    _refuses(conn, "bad_root", root_type="transferred")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    other = _store(
        conn,
        asset_class="attached_good",
        asset_id="asset-1",
        root_event_id="evt-good",
        root_type="attached_good_issued",
    )
    assert other["asset_class"] == "attached_good"
    assert other["one_root"] is True
    assert other["routes_sol"] is False
    assert _rows(conn) == [
        ("attached_good", "asset-1", "evt-good", "attached_good_issued", 0, 1),
        ("item_instance", "asset-1", "evt-root-1", "minted", 0, 1),
    ]


def test_a_destroyed_asset_stays_readable() -> None:
    conn = _private()
    kept = _store(
        conn,
        asset_id="asset-gone",
        root_event_id="evt-gone",
        root_type="crafted",
        destroyed=True,
    )
    assert kept["readable"] is True
    assert kept["one_root"] is True
    assert kept["event"] == "provenance.root_created"
    assert kept["routes_sol"] is False
    assert kept["holds_sol"] is False
    assert kept["writes_balance"] is False
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        asset_id="asset-gone",
        root_event_id="evt-gone",
        root_type="crafted",
        destroyed=True,
    )
    assert again == kept
    _refuses(
        conn,
        "second_root",
        asset_id="asset-gone",
        root_event_id="evt-other",
        root_type="minted",
    )
    _refuses(
        conn,
        "second_root",
        asset_id="asset-gone",
        root_event_id="evt-gone",
        root_type="crafted",
        destroyed=True,
        root_kept=False,
    )
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [
        ("item_instance", "asset-gone", "evt-gone", "crafted", 1, 1),
    ]


def test_the_table_rejects_an_update_and_a_delete() -> None:
    conn = _private()
    _store(conn)
    _store(
        conn,
        asset_id="asset-gone",
        root_event_id="evt-gone",
        root_type="crafted",
        destroyed=True,
    )
    before = _rows(conn)
    for sql in (
        "UPDATE live_provenance_root SET root_type = 'imported'",
        "DELETE FROM live_provenance_root",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == before


def test_store_provenance_root_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_provenance_root(  # type: ignore[misc]
            conn,
            "item_instance",
            "asset-1",
            "evt-root-1",
            "minted",
        )
    except TypeError:
        pass
    else:
        raise AssertionError("root")
    assert _tables(conn) == []


def test_the_store_does_not_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_provenance_root.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
