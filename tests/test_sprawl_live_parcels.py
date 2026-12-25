from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_parcels as live
import sprawl_parcel_geometry as geometry


FLAGS = ("holds_sol", "writes_balance", "routes_sol")


def _private() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    listed = connection.execute("PRAGMA database_list").fetchall()
    assert listed == [(0, "main", "")]
    return connection


def _names(connection: sqlite3.Connection) -> list[str]:
    return [
        str(row[0])
        for row in connection.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )
    ]


def _fingerprint(connection: sqlite3.Connection):
    names = _names(connection)
    schema = connection.execute(
        """
        SELECT name, sql FROM sqlite_master
        WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """
    ).fetchall()
    parcels = []
    cells = []
    if "live_parcel" in names:
        parcels = connection.execute(
            "SELECT parcel_id, is_main FROM live_parcel ORDER BY parcel_id"
        ).fetchall()
    if "live_parcel_cell" in names:
        cells = connection.execute(
            """
            SELECT parcel_id, x, y, z FROM live_parcel_cell
            ORDER BY parcel_id, x, y, z
            """
        ).fetchall()
    return (connection.total_changes, schema, parcels, cells)


def _columns(connection: sqlite3.Connection, table: str) -> list[str]:
    return [str(row[1]) for row in connection.execute(f"PRAGMA table_info({table})")]


def _seed(connection: sqlite3.Connection, **overrides: object):
    payload = {
        "parcel_id": "parcel-main",
        "cells": [[0, 0, 0]],
        "minimum_plot_size": 1,
        "max_extent_x": 8,
        "max_extent_y": 8,
        "max_extent_z": 8,
    }
    payload.update(overrides)
    return live.seed_parcel(connection, **payload)


def _grow(connection: sqlite3.Connection, **overrides: object):
    payload = {
        "parcel_id": "parcel-main",
        "added": [[1, 0, 0]],
        "blocking_walls": [],
        "minimum_plot_size": 1,
        "max_extent_x": 8,
        "max_extent_y": 8,
        "max_extent_z": 8,
    }
    payload.update(overrides)
    return live.grow_parcel(connection, **payload)


def test_schema_is_only_the_live_tables() -> None:
    connection = _private()
    live.ensure_schema(connection)
    live.ensure_schema(connection)
    assert _names(connection) == ["live_parcel", "live_parcel_cell"]
    assert _columns(connection, "live_parcel") == ["parcel_id", "is_main"]
    assert _columns(connection, "live_parcel_cell") == ["parcel_id", "x", "y", "z"]
    banned = {"lamport", "balance", "fee"}
    assert banned.isdisjoint(_columns(connection, "live_parcel"))
    assert banned.isdisjoint(_columns(connection, "live_parcel_cell"))


def test_seed_stores_occupied_cells_and_keeps_the_main_parcel(tmp_path: Path) -> None:
    path = tmp_path / "live-parcels.sqlite"
    connection = sqlite3.connect(path)
    empty = _fingerprint(connection)
    with pytest.raises(geometry.ParcelGeometryError) as refused:
        _seed(connection, cells=[[0, 0, 0], [1, 0, 0], [0, 1, 0]])
    assert refused.value.code == "not_rectangular"
    assert _fingerprint(connection) == empty

    seeded = _seed(connection)
    assert seeded["stored"] is True
    assert seeded["is_main"] is True
    assert seeded["parcel_id"] == "parcel-main"
    assert seeded["canonical"] == "occupied_cell"
    assert seeded["used_bounds"] is False
    assert seeded["cells"] == [[0, 0, 0]]
    side = _seed(connection, parcel_id="parcel-side", cells=[[3, 0, 0]])
    assert side["stored"] is True
    assert side["is_main"] is False
    assert connection.execute(
        "SELECT parcel_id, is_main FROM live_parcel ORDER BY parcel_id"
    ).fetchall() == [("parcel-main", 1), ("parcel-side", 0)]
    assert connection.execute(
        "SELECT parcel_id, x, y, z FROM live_parcel_cell ORDER BY parcel_id"
    ).fetchall() == [
        ("parcel-main", 0, 0, 0),
        ("parcel-side", 3, 0, 0),
    ]

    occupied = _fingerprint(connection)
    for flag in FLAGS:
        with pytest.raises(geometry.ParcelGeometryError) as refused:
            _seed(connection, parcel_id="parcel-money", cells=[[5, 0, 0]], **{flag: True})
        assert refused.value.code == flag
        assert _fingerprint(connection) == occupied
    with pytest.raises(live.LiveParcelError) as same_id:
        _seed(connection, parcel_id="parcel-main", cells=[[4, 0, 0]])
    assert same_id.value.code == "parcel_exists"
    assert _fingerprint(connection) == occupied
    connection.close()

    again = sqlite3.connect(path)
    assert again.execute(
        "SELECT parcel_id, is_main FROM live_parcel WHERE parcel_id = 'parcel-main'"
    ).fetchone() == ("parcel-main", 1)
    assert again.execute(
        "SELECT x, y, z FROM live_parcel_cell WHERE parcel_id = 'parcel-main'"
    ).fetchall() == [(0, 0, 0)]
    again.close()


def test_overlapping_seed_is_refused_and_writes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    connection = _private()
    _seed(connection)
    seen: dict[str, object] = {}
    real = live.geometry.check_new_seed_against

    def against(**kwargs: object):
        seen["other_cells"] = kwargs["other_cells"]
        seen["cells"] = kwargs["cells"]
        return real(**kwargs)

    monkeypatch.setattr(live.geometry, "check_new_seed_against", against)
    before = _fingerprint(connection)
    with pytest.raises(geometry.ParcelGeometryError) as refused:
        _seed(connection, parcel_id="parcel-overlap", cells=[[0, 0, 0], [1, 0, 0]])
    assert refused.value.code == "submerged"
    assert seen["cells"] == [[0, 0, 0], [1, 0, 0]]
    assert [0, 0, 0] in seen["other_cells"]
    assert _fingerprint(connection) == before
    assert connection.execute(
        "SELECT parcel_id, is_main FROM live_parcel"
    ).fetchall() == [("parcel-main", 1)]


def test_growth_goes_through_the_check_and_keeps_the_main_parcel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = _private()
    _seed(connection)
    _seed(connection, parcel_id="parcel-side", cells=[[3, 0, 0]])
    main_row = connection.execute(
        "SELECT parcel_id, is_main FROM live_parcel WHERE parcel_id = 'parcel-main'"
    ).fetchone()
    seen: dict[str, object] = {}
    real = live.geometry.check_parcel_growth

    def grow(**kwargs: object):
        seen["cells"] = kwargs["cells"]
        seen["added"] = kwargs["added"]
        seen["other_cells"] = kwargs["other_cells"]
        seen["blocking_walls"] = kwargs["blocking_walls"]
        return real(**kwargs)

    monkeypatch.setattr(live.geometry, "check_parcel_growth", grow)
    for flag in FLAGS:
        before = _fingerprint(connection)
        with pytest.raises(geometry.ParcelGeometryError) as refused:
            _grow(connection, **{flag: True})
        assert refused.value.code == flag
        assert _fingerprint(connection) == before

    blocked = _fingerprint(connection)
    with pytest.raises(geometry.ParcelGeometryError) as refused:
        _grow(
            connection,
            blocking_walls=[{"cell": [0, 0, 0], "face": "x+"}],
        )
    assert refused.value.code == "blocked_by_wall"
    assert seen["blocking_walls"] == [{"cell": [0, 0, 0], "face": "x+"}]
    assert _fingerprint(connection) == blocked

    with pytest.raises(geometry.ParcelGeometryError) as refused:
        _grow(connection, added=[[1, 1, 0]])
    assert refused.value.code == "not_adjacent"
    assert _fingerprint(connection) == blocked

    with pytest.raises(geometry.ParcelGeometryError) as refused:
        _grow(connection, parcel_id="parcel-main", added=[[3, 0, 0]])
    assert refused.value.code == "overlap"
    assert [3, 0, 0] in seen["other_cells"]
    assert _fingerprint(connection) == blocked

    missing = _private()
    with pytest.raises(geometry.ParcelGeometryError) as refused:
        _grow(missing, parcel_id="parcel-absent", added=[[0, 0, 0]])
    assert refused.value.code == "not_adjacent"
    assert _names(missing) == []

    grown = _grow(connection)
    assert grown["stored"] is True
    assert grown["is_main"] is True
    assert grown["canonical"] == "occupied_cell"
    assert [0, 0, 0] in grown["cells"]
    assert [1, 0, 0] in grown["cells"]
    assert seen["cells"] == [[0, 0, 0]]
    assert seen["added"] == [[1, 0, 0]]
    assert connection.execute(
        "SELECT parcel_id, is_main FROM live_parcel WHERE parcel_id = 'parcel-main'"
    ).fetchone() == main_row == ("parcel-main", 1)
    assert connection.execute(
        "SELECT parcel_id, x, y, z FROM live_parcel_cell ORDER BY parcel_id, x, y, z"
    ).fetchall() == [
        ("parcel-main", 0, 0, 0),
        ("parcel-main", 1, 0, 0),
        ("parcel-side", 3, 0, 0),
    ]
    assert connection.execute("SELECT COUNT(*) FROM live_parcel").fetchone() == (2,)


def test_membership_is_answered_from_stored_cells(monkeypatch: pytest.MonkeyPatch) -> None:
    connection = _private()
    empty = _fingerprint(connection)
    missed = live.parcel_membership(connection, point=[0, 0, 0])
    assert missed["parcel_id"] is None
    assert missed["outside"] is True
    assert missed["canonical"] == "occupied_cell"
    assert missed["used_bounds"] is False
    assert missed["stored"] is False
    assert _fingerprint(connection) == empty
    assert _names(connection) == []

    _seed(connection)
    _seed(connection, parcel_id="parcel-side", cells=[[3, 0, 0]])
    _grow(connection)
    seen: dict[str, object] = {}
    real = live.geometry.check_parcel_membership

    def member(**kwargs: object):
        seen["parcels"] = kwargs["parcels"]
        seen["point"] = kwargs["point"]
        return real(**kwargs)

    monkeypatch.setattr(live.geometry, "check_parcel_membership", member)
    for flag in FLAGS:
        before = _fingerprint(connection)
        with pytest.raises(geometry.ParcelGeometryError) as refused:
            live.parcel_membership(connection, point=[0, 0, 0], **{flag: True})
        assert refused.value.code == flag
        assert _fingerprint(connection) == before

    found = live.parcel_membership(connection, point=[1, 0, 0])
    assert found["parcel_id"] == "parcel-main"
    assert found["outside"] is False
    assert found["used_bounds"] is False
    side = live.parcel_membership(connection, point=[3, 0, 0])
    assert side["parcel_id"] == "parcel-side"
    assert side["outside"] is False
    above = live.parcel_membership(connection, point=[0, 0, 1])
    assert above["parcel_id"] is None
    assert above["outside"] is True
    gap = live.parcel_membership(connection, point=[2, 0, 0])
    assert gap["outside"] is True
    stored = {item["parcel_id"]: item["cells"] for item in seen["parcels"]}
    assert stored["parcel-main"] == [[0, 0, 0], [1, 0, 0]]
    assert stored["parcel-side"] == [[3, 0, 0]]
    assert seen["point"] == [2, 0, 0]

    connection.execute(
        "INSERT INTO live_parcel (parcel_id, is_main) VALUES ('parcel-ghost', 0)"
    )
    connection.execute(
        "INSERT INTO live_parcel_cell (parcel_id, x, y, z) VALUES ('parcel-ghost', 0, 0, 0)"
    )
    before = _fingerprint(connection)
    with pytest.raises(geometry.ParcelGeometryError) as refused:
        live.parcel_membership(connection, point=[0, 0, 0])
    assert refused.value.code == "ambiguous"
    assert _fingerprint(connection) == before
    assert connection.execute(
        "SELECT parcel_id, is_main FROM live_parcel WHERE parcel_id = 'parcel-main'"
    ).fetchone() == ("parcel-main", 1)


def test_there_is_no_delete_and_the_runtime_is_not_wired() -> None:
    source = (NODE / "src" / "sprawl_live_parcels.py").read_text(encoding="utf-8")
    runtime = (NODE / "src" / "sprawl_node_runtime.py").read_text(encoding="utf-8")
    api = (NODE / "src" / "sprawl_node_api.py").read_text(encoding="utf-8")
    schema = (NODE / "src" / "sprawl_node_schema_v1.sql").read_text(encoding="utf-8")
    assert "DELETE" not in source
    assert "DROP" not in source
    assert "UPDATE" not in source
    assert "lamport" not in source
    assert "fee" not in source
    assert "sqlite3.connect" not in source
    assert "sprawl_node_runtime" not in source
    assert "sprawl_node_api" not in source
    assert "sprawl_live_parcels" not in runtime
    assert "sprawl_live_parcels" not in api
    assert "live_parcel" not in schema
    assert not any("delete" in name.lower() for name in dir(live))
