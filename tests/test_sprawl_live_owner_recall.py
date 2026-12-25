from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_owner_recall as live  # noqa: E402
import sprawl_owner_recall as recall  # noqa: E402


OWNER = "owner-1"
OTHER = "owner-9"
POSSESSOR = "custodian-1"
ASSET = "asset-1"
LOCATION = "owner-loc-1"
COLUMNS = [
    "asset_ref",
    "owner_subject_id",
    "possessor_subject_id",
    "location_ref",
    "blocker_kind",
    "blocker_id",
    "block_ends_at",
    "recall_blocked",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-owner-recall-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _payload(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "asset_ref": ASSET,
        "owner_subject_id": OWNER,
        "possessor_subject_id": POSSESSOR,
        "owner_location_ref": LOCATION,
        "blocker_kind": "",
        "blocker_id": "",
        "block_ends_at": None,
    }
    body.update(overrides)
    return body


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    return live.store_recall(conn, **_payload(**overrides))


def _row(conn: sqlite3.Connection, asset_ref: str = ASSET) -> tuple:
    found = conn.execute(
        """
        SELECT asset_ref, owner_subject_id, possessor_subject_id, location_ref,
               blocker_kind, blocker_id, block_ends_at, recall_blocked
        FROM live_owner_recall
        WHERE asset_ref = ?
        """,
        (asset_ref,),
    ).fetchone()
    assert found is not None
    return found


def _tables(conn: sqlite3.Connection) -> list[str]:
    return [
        name
        for (name,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        )
    ]


def _open_row() -> tuple:
    return (ASSET, OWNER, OWNER, LOCATION, "", "", None, 0)


def test_an_open_recall_stores_the_owner_as_possessor() -> None:
    conn = _private()
    opened = _store(conn, block_ends_at="2026-12-01T00:00:00Z", blocker_id="ignored")
    assert opened == {
        "kind": "owner_recall",
        "owner_subject_id": OWNER,
        "possessor_subject_id": OWNER,
        "location_ref": LOCATION,
        "recall_blocked": False,
        "blocker_kind": "",
        "blocker_id": "",
        "block_ends_at": None,
        "event": "owner_recall",
        "holds_sol": False,
        "writes_balance": False,
        "item_deleted": False,
    }
    assert "asset_ref" not in opened
    assert _tables(conn) == ["live_owner_recall"]
    names = [row[1] for row in conn.execute("PRAGMA table_info(live_owner_recall)")]
    assert names == COLUMNS
    for name in names:
        lowered = name.lower()
        assert "lamport" not in lowered
        assert "balance" not in lowered
        assert "fee" not in lowered
        assert "sol" not in lowered
    assert _row(conn) == _open_row()


def test_a_refused_first_store_writes_nothing() -> None:
    conn = _private()
    try:
        _store(conn, holds_sol=True)
    except recall.OwnerRecallError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("owner_unchanged", {"owner_changed": True}),
        ("item_deleted", {"item_deleted": True}),
        ("bad_blocker", {"blocker_kind": "royalty", "blocker_id": "royalty-1"}),
        ("blocker_unnamed", {"blocker_kind": "wrap", "blocker_id": ""}),
        ("id_missing", {"asset_ref": ""}),
        ("id_missing", {"owner_subject_id": ""}),
        ("id_missing", {"owner_location_ref": ""}),
        ("id_missing", {"possessor_subject_id": None}),
    )
    for code, overrides in refused:
        try:
            _store(conn, **overrides)
        except recall.OwnerRecallError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_owner_recall").fetchone()[0] == 0


def test_a_named_block_stores_the_possessor_and_not_the_owner_location() -> None:
    conn = _private()
    blocked = _store(
        conn,
        blocker_kind="wrap",
        blocker_id="wrap-9",
        block_ends_at="2026-12-01T00:00:00Z",
    )
    assert blocked["recall_blocked"] is True
    assert blocked["possessor_subject_id"] == POSSESSOR
    assert blocked["owner_subject_id"] == OWNER
    assert blocked["location_ref"] == ""
    assert blocked["blocker_kind"] == "wrap"
    assert blocked["blocker_id"] == "wrap-9"
    assert blocked["block_ends_at"] == "2026-12-01T00:00:00Z"
    assert blocked["event"] == ""
    assert blocked["holds_sol"] is False
    assert blocked["writes_balance"] is False
    assert blocked["item_deleted"] is False
    assert _row(conn) == (
        ASSET,
        OWNER,
        POSSESSOR,
        "",
        "wrap",
        "wrap-9",
        "2026-12-01T00:00:00Z",
        1,
    )


def test_clearing_the_block_returns_possession_to_the_owner() -> None:
    conn = _private()
    _store(
        conn,
        blocker_kind="custody",
        blocker_id="custody-4",
        block_ends_at="2026-12-01T00:00:00Z",
    )
    opened = _store(conn, block_ends_at="2026-12-01T00:00:00Z")
    assert opened["event"] == "owner_recall"
    assert opened["recall_blocked"] is False
    assert opened["possessor_subject_id"] == OWNER
    assert opened["location_ref"] == LOCATION
    assert opened["blocker_kind"] == ""
    assert opened["blocker_id"] == ""
    assert opened["block_ends_at"] is None
    assert opened["owner_subject_id"] == OWNER
    assert _row(conn) == _open_row()


def test_a_different_owner_is_refused() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    for overrides in (
        {"owner_subject_id": OTHER},
        {"owner_subject_id": OTHER, "holds_sol": True, "owner_changed": True},
    ):
        try:
            _store(conn, **overrides)
        except recall.OwnerRecallError as exc:
            assert exc.code == "owner_mismatch"
        else:
            raise AssertionError("owner_mismatch")
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert _row(conn) == _open_row()


def test_a_repeat_is_status_mismatch() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    for overrides in (
        {},
        {"holds_sol": True},
        {"owner_changed": True},
        {"item_deleted": True},
        {"blocker_id": "ignored", "block_ends_at": "2026-12-01T00:00:00Z"},
    ):
        try:
            _store(conn, **overrides)
        except recall.OwnerRecallError as exc:
            assert exc.code == "status_mismatch"
        else:
            raise AssertionError("status_mismatch")
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert _row(conn) == _open_row()


def test_a_new_owner_location_updates_the_row() -> None:
    conn = _private()
    _store(conn)
    moved = _store(conn, owner_location_ref="owner-loc-2")
    assert moved["location_ref"] == "owner-loc-2"
    assert moved["possessor_subject_id"] == OWNER
    assert moved["owner_subject_id"] == OWNER
    assert moved["event"] == "owner_recall"
    assert moved["holds_sol"] is False
    assert _row(conn) == (ASSET, OWNER, OWNER, "owner-loc-2", "", "", None, 0)


def test_a_blocker_change_keeps_the_owner() -> None:
    conn = _private()
    _store(
        conn,
        blocker_kind="wrap",
        blocker_id="wrap-9",
        block_ends_at="2026-12-01T00:00:00Z",
    )
    swapped = _store(
        conn,
        possessor_subject_id="actor-3",
        blocker_kind="custody",
        blocker_id="custody-4",
        block_ends_at=None,
    )
    assert swapped["recall_blocked"] is True
    assert swapped["possessor_subject_id"] == "actor-3"
    assert swapped["owner_subject_id"] == OWNER
    assert swapped["location_ref"] == ""
    assert swapped["holds_sol"] is False
    assert _row(conn) == (
        ASSET,
        OWNER,
        "actor-3",
        "",
        "custody",
        "custody-4",
        None,
        1,
    )
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _store(
            conn,
            possessor_subject_id="actor-3",
            blocker_kind="custody",
            blocker_id="custody-4",
            holds_sol=True,
        )
    except recall.OwnerRecallError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_a_later_refusal_writes_nothing() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("holds_sol", {"owner_location_ref": "owner-loc-3", "holds_sol": True}),
        (
            "server_balance",
            {"owner_location_ref": "owner-loc-3", "writes_balance": True},
        ),
        (
            "owner_unchanged",
            {"owner_location_ref": "owner-loc-3", "owner_changed": True},
        ),
        ("item_deleted", {"owner_location_ref": "owner-loc-3", "item_deleted": True}),
        (
            "bad_blocker",
            {"blocker_kind": "royalty", "blocker_id": "royalty-1"},
        ),
        ("blocker_unnamed", {"blocker_kind": "lease", "blocker_id": ""}),
        ("id_missing", {"owner_location_ref": ""}),
        ("id_missing", {"asset_ref": ""}),
    )
    for code, overrides in refused:
        try:
            _store(conn, **overrides)
        except recall.OwnerRecallError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert _row(conn) == _open_row()


def test_two_assets_stay_separate() -> None:
    conn = _private()
    _store(conn)
    second = _store(
        conn,
        asset_ref="asset-2",
        blocker_kind="lease",
        blocker_id="lease-3",
        possessor_subject_id="actor-8",
    )
    assert second["recall_blocked"] is True
    assert second["possessor_subject_id"] == "actor-8"
    assert second["owner_subject_id"] == OWNER
    assert second["blocker_kind"] == "lease"
    assert second["blocker_id"] == "lease-3"
    assert _row(conn) == _open_row()
    assert _row(conn, "asset-2") == (
        "asset-2",
        OWNER,
        "actor-8",
        "",
        "lease",
        "lease-3",
        None,
        1,
    )
    assert conn.execute("SELECT COUNT(*) FROM live_owner_recall").fetchone()[0] == 2
