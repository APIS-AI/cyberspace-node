from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_live_possession as live  # noqa: E402
import sprawl_possession as possession  # noqa: E402


OWNER = "owner-1"
OTHER = "actor-2"
COLUMNS = [
    "possession_id",
    "asset_ref",
    "owner_subject_id",
    "possessor_subject_id",
    "possessor_subject_type",
    "location_type",
    "location_ref",
    "record_state",
    "effective_from",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-possession-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _store(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "possession_id": "poss-1",
        "asset_ref": "item:item-1",
        "owner_subject_id": OWNER,
        "possessor_subject_id": OWNER,
        "possessor_subject_type": "canonical_identity",
        "location_type": "inventory",
        "location_ref": "inv-owner-1",
        "record_state": "present",
        "effective_from": 1_700_000_000,
    }
    payload.update(overrides)
    return live.store_possession(conn, **payload)


def _row(conn: sqlite3.Connection, possession_id: str = "poss-1") -> tuple:
    found = conn.execute(
        """
        SELECT possession_id, asset_ref, owner_subject_id, possessor_subject_id,
               possessor_subject_type, location_type, location_ref, record_state,
               effective_from
        FROM live_possession
        WHERE possession_id = ?
        """,
        (possession_id,),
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


def test_a_present_item_stores_the_owner_as_the_possessor() -> None:
    conn = _private()
    stored = _store(conn)
    assert stored == {
        "kind": "possession_change",
        "event": "possession_changed",
        "possession_id": "poss-1",
        "asset_ref": "item:item-1",
        "owner_subject_id": OWNER,
        "possessor_subject_id": OWNER,
        "possessor_subject_type": "canonical_identity",
        "location_type": "inventory",
        "location_ref": "inv-owner-1",
        "record_state": "present",
        "effective_from": 1_700_000_000,
        "owner_changed": False,
        "item_deleted": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _row(conn) == (
        "poss-1",
        "item:item-1",
        OWNER,
        OWNER,
        "canonical_identity",
        "inventory",
        "inv-owner-1",
        "present",
        1_700_000_000,
    )
    assert _tables(conn) == ["live_possession"]
    columns = [info[1] for info in conn.execute("PRAGMA table_info(live_possession)")]
    assert columns == COLUMNS
    for name in columns:
        for banned in ("lamport", "balance", "fee", "sol"):
            assert banned not in name


def test_a_refused_first_store_writes_nothing() -> None:
    conn = _private()
    try:
        _store(conn, holds_sol=True)
    except possession.PossessionError as exc:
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
        ("bad_state", {"record_state": "gone"}),
        ("bad_subject_type", {"possessor_subject_type": "avatar"}),
        ("bad_location", {"location_type": "pocket"}),
        ("id_missing", {"possession_id": ""}),
        ("id_missing", {"location_ref": ""}),
        ("bad_time", {"effective_from": "1700000000"}),
    )
    for code, overrides in refused:
        try:
            _store(conn, **overrides)
        except possession.PossessionError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_possession").fetchone()[0] == 0


def test_a_handoff_keeps_the_owner() -> None:
    conn = _private()
    _store(conn)
    handed = _store(
        conn,
        possessor_subject_id=OTHER,
        possessor_subject_type="local_actor",
        location_type="room",
        location_ref="room-9",
        effective_from=1_700_000_100,
    )
    assert handed["event"] == "possession_changed"
    assert handed["owner_subject_id"] == OWNER
    assert handed["possessor_subject_id"] == OTHER
    assert handed["possessor_subject_type"] == "local_actor"
    assert handed["location_type"] == "room"
    assert handed["location_ref"] == "room-9"
    assert handed["owner_changed"] is False
    assert handed["item_deleted"] is False
    assert handed["holds_sol"] is False
    assert handed["writes_balance"] is False
    assert _row(conn) == (
        "poss-1",
        "item:item-1",
        OWNER,
        OTHER,
        "local_actor",
        "room",
        "room-9",
        "present",
        1_700_000_100,
    )
    booth = _store(
        conn,
        possessor_subject_id="booth-operator",
        possessor_subject_type="service_principal",
        location_type="booth",
        location_ref="booth-3",
        effective_from=1_700_000_200,
    )
    assert booth["owner_subject_id"] == OWNER
    assert booth["possessor_subject_id"] == "booth-operator"
    assert booth["location_type"] == "booth"
    vault = _store(
        conn,
        possessor_subject_id="vault-operator",
        possessor_subject_type="service_principal",
        location_type="vault",
        location_ref="vault-7",
        effective_from=1_700_000_300,
    )
    assert vault["owner_subject_id"] == OWNER
    assert vault["location_type"] == "vault"
    assert vault["location_ref"] == "vault-7"
    contained = _store(
        conn,
        possessor_subject_id=OWNER,
        possessor_subject_type="canonical_identity",
        location_type="container",
        location_ref="bag-1",
        effective_from=1_700_000_400,
    )
    assert contained["owner_subject_id"] == OWNER
    assert contained["possessor_subject_id"] == OWNER
    assert contained["location_type"] == "container"
    assert _row(conn)[1] == "item:item-1"
    assert _row(conn)[2] == OWNER
    assert conn.execute("SELECT COUNT(*) FROM live_possession").fetchone()[0] == 1


def test_each_state_stays_on_the_same_row() -> None:
    conn = _private()
    _store(conn)
    moment = 1_700_000_000
    for state in ("reserved", "in_transit", "lost", "quarantined", "present"):
        moment += 10
        seen = _store(conn, record_state=state, effective_from=moment)
        assert seen["record_state"] == state
        assert seen["owner_subject_id"] == OWNER
        assert seen["possessor_subject_id"] == OWNER
        assert seen["item_deleted"] is False
        assert seen["owner_changed"] is False
        assert seen["holds_sol"] is False
        assert seen["writes_balance"] is False
        assert _row(conn)[2] == OWNER
        assert _row(conn)[7] == state
        assert _row(conn)[8] == moment
    assert conn.execute("SELECT COUNT(*) FROM live_possession").fetchone()[0] == 1


def test_a_different_owner_or_asset_is_a_possession_mismatch() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    mismatched = (
        {"asset_ref": "item:other", "holds_sol": True},
        {"owner_subject_id": OTHER, "owner_changed": True, "holds_sol": True},
        {
            "asset_ref": "item:other",
            "owner_subject_id": OTHER,
            "possessor_subject_id": OTHER,
        },
    )
    for overrides in mismatched:
        try:
            _store(conn, **overrides)
        except possession.PossessionError as exc:
            assert exc.code == "possession_mismatch"
        else:
            raise AssertionError("possession_mismatch")
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert _row(conn)[1] == "item:item-1"
    assert _row(conn)[2] == OWNER
    assert _row(conn)[3] == OWNER


def test_a_refused_change_leaves_the_row() -> None:
    conn = _private()
    _store(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("owner_unchanged", {"owner_changed": True}),
        ("item_deleted", {"item_deleted": True}),
        ("bad_state", {"record_state": "gone"}),
        ("bad_location", {"location_type": "pocket"}),
        ("bad_time", {"effective_from": None}),
        ("bad_subject_type", {"possessor_subject_type": ""}),
    )
    for code, overrides in refused:
        try:
            _store(conn, **overrides)
        except possession.PossessionError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert _row(conn)[2] == OWNER
    assert _row(conn)[3] == OWNER
    assert _row(conn)[5] == "inventory"
    assert _row(conn)[7] == "present"
    assert _row(conn)[8] == 1_700_000_000


def test_two_possessions_stay_separate() -> None:
    conn = _private()
    _store(conn)
    second = _store(
        conn,
        possession_id="poss-2",
        asset_ref="item:item-2",
        possessor_subject_id=OTHER,
        possessor_subject_type="local_actor",
        location_type="room",
        location_ref="room-9",
        record_state="reserved",
        effective_from=1_700_000_050,
    )
    assert second["possession_id"] == "poss-2"
    assert second["owner_subject_id"] == OWNER
    assert second["possessor_subject_id"] == OTHER
    assert second["asset_ref"] == "item:item-2"
    moved = _store(
        conn,
        possession_id="poss-2",
        asset_ref="item:item-2",
        location_type="vault",
        location_ref="vault-7",
        possessor_subject_id="vault-operator",
        possessor_subject_type="service_principal",
        record_state="present",
        effective_from=1_700_000_080,
    )
    assert moved["owner_subject_id"] == OWNER
    assert moved["asset_ref"] == "item:item-2"
    assert moved["location_type"] == "vault"
    first = _row(conn)
    other = _row(conn, "poss-2")
    assert first[1:8] == (
        "item:item-1",
        OWNER,
        OWNER,
        "canonical_identity",
        "inventory",
        "inv-owner-1",
        "present",
    )
    assert other[1:8] == (
        "item:item-2",
        OWNER,
        "vault-operator",
        "service_principal",
        "vault",
        "vault-7",
        "present",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_possession").fetchone()[0] == 2
