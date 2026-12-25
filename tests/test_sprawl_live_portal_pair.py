from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_portal_pair as live  # noqa: E402
import sprawl_portal_pair as portal_pair  # noqa: E402


COLUMNS = ["portal_id", "shape", "effective_traversal", "charged"]

ACTIVATED_ROW = ("portal-1", "axis_aligned_rectangle", "activated", 0)
DEACTIVATED_ROW = ("portal-1", "axis_aligned_rectangle", "deactivated", 0)
POINT_ROW = ("portal-1", "point", "activated", 0)


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-portal-pair-")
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
        "portal_id": "portal-1",
        "source_placed": True,
        "destination_placed": True,
        "source_room_name": "Hall",
        "destination_room_name": "Garden",
        "source_label": None,
        "destination_label": None,
        "shape": "axis_aligned_rectangle",
        "symmetry_mode": "matched",
        "visual_state": "open",
        "traversal_state": "activated",
        "viewer_has_access": True,
        "source_cooldown": 0,
        "destination_cooldown": 0,
        "source_capacity_mode": "unlimited",
        "destination_capacity_mode": "unlimited",
        "source_capacity_limit": None,
        "destination_capacity_limit": None,
        "traversing": False,
        "fee_due": False,
        "paid": False,
        "destination_available": True,
        "fail_state": None,
        "discoverability": "visible_on_map",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    body.update(overrides)
    return live.store_portal_pair(conn, **body)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return list(
        conn.execute(
            """
            SELECT portal_id, shape, effective_traversal, charged
            FROM live_portal_pair
            ORDER BY portal_id, shape, effective_traversal, charged
            """
        )
    )


def _refuses(conn: sqlite3.Connection, code: str, **overrides: object) -> None:
    try:
        _store(conn, **overrides)
    except portal_pair.PortalPairError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _quiet(result: dict[str, object]) -> None:
    assert result["charged"] is False
    assert result["stored"] is False
    assert result["holds_sol"] is False
    assert result["writes_balance"] is False
    assert result["routes_sol"] is False
    assert "signature" not in result


def _stays_off(dumped: str) -> None:
    assert "Hall" not in dumped
    assert "Garden" not in dumped
    assert "unlimited" not in dumped
    assert "single_file" not in dumped
    assert "bounded_count" not in dumped
    assert "visible_on_map" not in dumped
    assert "matched" not in dumped
    assert "hidden_but_usable_if_known" not in dumped


def test_a_matched_pair_records_the_portal() -> None:
    conn = _private()
    created = _store(conn)
    _quiet(created)
    assert created["portal_id"] == "portal-1"
    assert created["shape"] == "axis_aligned_rectangle"
    assert created["effective_traversal"] == "activated"
    assert created["symmetry_mode"] == "matched"
    assert created["cooldown"] == 0
    assert _tables(conn) == ["live_portal_pair"]
    assert "live_boundary_crossing" not in _tables(conn)
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_portal_pair)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
        assert "credit" not in lowered
        assert "cooldown" not in lowered
        assert "capacity" not in lowered
        assert "room" not in lowered
        assert "label" not in lowered
    before = _dump(conn)
    changes = conn.total_changes
    again = _store(
        conn,
        source_cooldown=4,
        destination_cooldown=9,
        source_capacity_mode="unlimited",
        destination_capacity_mode="single_file",
    )
    _quiet(again)
    assert again["cooldown"] == 9
    assert again["capacity_mode"] == "single_file"
    assert again["capacity_limit"] is None
    assert again["effective_traversal"] == "activated"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    unpaid = _store(conn, traversing=True, fee_due=True, paid=False)
    _quiet(unpaid)
    assert unpaid["fee_evaluated"] is True
    assert unpaid["fail_state"] == "unpaid"
    assert unpaid["effective_traversal"] == "activated"
    assert _dump(conn) == before
    assert conn.total_changes == changes
    paid = _store(conn, traversing=True, fee_due=True, paid=True)
    _quiet(paid)
    assert paid["fee_evaluated"] is True
    assert paid["fail_state"] is None
    assert paid["traversable"] is True
    assert _dump(conn) == before
    assert conn.total_changes == changes
    unplaced = _store(conn, destination_placed=False)
    _quiet(unplaced)
    assert unplaced["effective_traversal"] == "deactivated"
    assert unplaced["fail_state"] == "unpaired"
    assert unplaced["usable"] is False
    point = _store(conn, shape="point")
    _quiet(point)
    assert point["shape"] == "point"
    assert point["effective_traversal"] == "activated"
    assert _rows(conn) == [ACTIVATED_ROW, DEACTIVATED_ROW, POINT_ROW]
    dumped = _dump(conn)
    assert "portal-1" in dumped
    assert "axis_aligned_rectangle" in dumped
    assert "activated" in dumped
    assert "deactivated" in dumped
    assert "point" in dumped
    _stays_off(dumped)


def test_a_refused_pair_writes_nothing() -> None:
    conn = _private()
    refused = (
        ("id_missing", {"portal_id": ""}),
        ("id_missing", {"portal_id": None}),
        ("bad_shape", {"shape": "mesh"}),
        ("asymmetric", {"symmetry_mode": "mirrored"}),
        ("bad_visual", {"visual_state": "ajar"}),
        ("bad_traversal", {"traversal_state": "locked"}),
        ("bad_discoverability", {"discoverability": "secret"}),
        ("negative_cooldown", {"source_cooldown": -1}),
        ("negative_cooldown", {"destination_cooldown": -5}),
        ("bad_capacity", {"source_capacity_mode": "many"}),
        (
            "bad_capacity",
            {
                "destination_capacity_mode": "bounded_count",
                "destination_capacity_limit": None,
            },
        ),
        (
            "bad_capacity",
            {"source_capacity_mode": "bounded_count", "source_capacity_limit": 0},
        ),
        ("access_denied", {"traversing": True, "viewer_has_access": False}),
        (
            "destination_unavailable",
            {"traversing": True, "destination_available": False},
        ),
        ("broken", {"fail_state": "broken"}),
        ("out_of_order", {"fail_state": "out_of_order"}),
        ("unpaid", {"fail_state": "unpaid", "traversing": True, "paid": True}),
        ("holds_sol", {"holds_sol": True}),
        ("writes_balance", {"writes_balance": True}),
        ("routes_sol", {"routes_sol": True}),
    )
    for code, overrides in refused:
        _refuses(conn, code, **overrides)
        assert _tables(conn) == []
    dumped = _dump(conn)
    assert "portal-1" not in dumped
    assert "axis_aligned_rectangle" not in dumped
    _stays_off(dumped)

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "asymmetric", symmetry_mode="mirrored")
    _refuses(conn, "bad_shape", shape="mesh")
    _refuses(conn, "holds_sol", holds_sol=True)
    _refuses(conn, "writes_balance", writes_balance=True)
    _refuses(conn, "routes_sol", routes_sol=True)
    _refuses(conn, "unpaid", fail_state="unpaid", traversing=True, paid=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_portal_pair").fetchone()[0] == 0


def test_a_different_charged_fact_leaves_the_row() -> None:
    conn = _private()
    live.ensure_schema(conn)
    conn.execute(
        """
        INSERT INTO live_portal_pair (
            portal_id, shape, effective_traversal, charged
        ) VALUES ('portal-1', 'axis_aligned_rectangle', 'activated', 1)
        """
    )
    before = _dump(conn)
    changes = conn.total_changes
    _refuses(conn, "history_rewrite")
    _refuses(
        conn,
        "history_rewrite",
        source_cooldown=9,
        destination_cooldown=4,
        destination_capacity_mode="bounded_count",
        destination_capacity_limit=2,
    )
    _refuses(conn, "asymmetric", symmetry_mode="mirrored")
    _refuses(conn, "holds_sol", holds_sol=True)
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _rows(conn) == [("portal-1", "axis_aligned_rectangle", "activated", 1)]
    unplaced = _store(conn, source_placed=False)
    _quiet(unplaced)
    point = _store(conn, shape="point")
    _quiet(point)
    assert _rows(conn) == [
        ("portal-1", "axis_aligned_rectangle", "activated", 1),
        DEACTIVATED_ROW,
        POINT_ROW,
    ]
    _stays_off(_dump(conn))


def test_a_charged_flag_that_is_not_a_bool_writes_nothing() -> None:
    conn = _private()
    original = live.check_portal_pair

    def not_a_bool(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["charged"] = "yes"
        return result

    live.check_portal_pair = not_a_bool
    try:
        created = _store(conn)
    finally:
        live.check_portal_pair = original
    assert created["charged"] == "yes"
    assert created["stored"] is False
    assert _tables(conn) == []
    dumped = _dump(conn)
    assert "portal-1" not in dumped
    assert "axis_aligned_rectangle" not in dumped


def test_a_recorded_string_that_is_not_a_string_writes_nothing() -> None:
    original = live.check_portal_pair
    for field in ("portal_id", "shape", "effective_traversal"):
        conn = _private()

        def not_text(*, _field: str = field, **kwargs: object) -> dict[str, object]:
            result = original(**kwargs)
            result[_field] = 7
            return result

        live.check_portal_pair = not_text
        try:
            created = _store(conn)
        finally:
            live.check_portal_pair = original
        assert created[field] == 7
        assert created["stored"] is False
        assert _tables(conn) == []
        dumped = _dump(conn)
        assert "portal-1" not in dumped
        assert "axis_aligned_rectangle" not in dumped
        assert "activated" not in dumped


def test_a_charge_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_portal_pair

    def charged(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["charged"] = True
        return result

    live.check_portal_pair = charged
    try:
        _refuses(conn, "history_rewrite")
        assert _tables(conn) == []
    finally:
        live.check_portal_pair = original

    kept = _store(conn)
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_portal_pair = charged
    try:
        _refuses(conn, "history_rewrite")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [ACTIVATED_ROW]
        _stays_off(_dump(conn))
    finally:
        live.check_portal_pair = original


def test_a_stored_pair_is_history_rewrite() -> None:
    conn = _private()
    original = live.check_portal_pair

    def stored(**kwargs: object) -> dict[str, object]:
        result = original(**kwargs)
        result["stored"] = True
        return result

    live.check_portal_pair = stored
    try:
        _refuses(conn, "history_rewrite", shape="point")
        assert _tables(conn) == []
    finally:
        live.check_portal_pair = original

    kept = _store(conn, shape="point")
    _quiet(kept)
    before = _dump(conn)
    changes = conn.total_changes
    live.check_portal_pair = stored
    try:
        _refuses(conn, "history_rewrite", shape="point")
        assert _dump(conn) == before
        assert conn.total_changes == changes
        assert _rows(conn) == [POINT_ROW]
    finally:
        live.check_portal_pair = original


def test_update_and_delete_are_refused() -> None:
    conn = _private()
    _refuses(conn, "asymmetric", symmetry_mode="mirrored")
    assert "live_portal_pair" not in _tables(conn)
    kept = _store(conn)
    _quiet(kept)
    assert _rows(conn) == [ACTIVATED_ROW]
    saved = _rows(conn)
    for sql in (
        "UPDATE live_portal_pair SET charged = 1",
        "DELETE FROM live_portal_pair",
    ):
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError as exc:
            assert "append_only" in str(exc)
        else:
            raise AssertionError(sql)
    assert _rows(conn) == saved


def test_store_portal_pair_is_keyword_only() -> None:
    conn = _private()
    try:
        live.store_portal_pair(conn, "portal-1")  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("portal_pair")
    assert _tables(conn) == []


def test_two_nodes_record_the_pair_and_leave_the_nodes_off_the_row() -> None:
    conn = _private()
    created = _store(
        conn,
        source_node_id="node-hall",
        destination_node_id="node-garden",
    )
    assert created["cross_node"] is True
    assert created["charged"] is False
    assert created["stored"] is False
    assert _rows(conn) == [("portal-1", "axis_aligned_rectangle", "activated", 0)]
    dumped = _dump(conn)
    assert "node-hall" not in dumped
    assert "node-garden" not in dumped
    before = dumped
    changes = conn.total_changes
    _refuses(conn, "same_node_only", same_node_only=True, portal_id="portal-locked")
    _refuses(conn, "node_missing", source_node_id="node-only")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert "portal-locked" not in _dump(conn)


def test_the_store_does_not_keep_a_balance_or_call_solana() -> None:
    source = (NODE / "src" / "sprawl_live_portal_pair.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "import solana" not in lowered
    assert "solders" not in lowered
    assert "urllib" not in source
    assert "requests" not in source
    assert "http.client" not in source
    assert "DELETE FROM live_" not in source
    assert "sprawl_live_boundary_crossing" not in source
    assert "check_boundary_crossing" not in source
    assert "check_room_membership" not in source
    assert "balance INTEGER" not in source
    assert "fee INTEGER" not in source
    assert "writes_balance INTEGER" not in source
    assert "lamports" not in source
    assert "cooldown INTEGER" not in source
    assert "capacity INTEGER" not in source
    body = source.split("CREATE TABLE", 1)[1].split("INSERT INTO", 1)[0]
    assert "cooldown" not in body
    assert "capacity" not in body
    assert "fee" not in body
    assert "room" not in body
    assert "label" not in body
    assert "visual" not in body
    assert "discover" not in body
    assert "symmetry" not in body
    assert "fail" not in body
    assert "source" not in body
    assert "destination" not in body
    assert "balance" not in body
    assert "lamport" not in body
