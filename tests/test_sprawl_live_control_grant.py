from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_control_grant as grants  # noqa: E402
import sprawl_live_control_grant as live  # noqa: E402


GRANTOR = "owner-1"
GRANTEE = "actor-2"
OTHER = "actor-9"
ASSET = "lamp-1"
COLUMNS = [
    "control_grant_id",
    "asset_ref",
    "grantee_subject_id",
    "grantee_subject_type",
    "grantor_subject_id",
    "grantor_subject_type",
    "control_scope",
    "record_state",
    "issued_at",
    "expires_at",
    "revoked_at",
    "revocation_reason",
]


def _private() -> sqlite3.Connection:
    directory = tempfile.mkdtemp(prefix="live-control-grant-")
    return sqlite3.connect(Path(directory) / "live.sqlite")


def _dump(conn: sqlite3.Connection) -> str:
    return "\n".join(conn.iterdump())


def _grant(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "control_grant_id": "grant-1",
        "asset_ref": ASSET,
        "grantee_subject_id": GRANTEE,
        "grantee_subject_type": "local_actor",
        "grantor_subject_id": GRANTOR,
        "grantor_subject_type": "canonical_identity",
        "control_scope": "use",
        "record_state": "active",
        "issued_at": 1_000,
        "expires_at": 2_000,
    }
    payload.update(overrides)
    return live.store_grant(conn, **payload)


def _revoke(conn: sqlite3.Connection, **overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "control_grant_id": "grant-1",
        "asset_ref": ASSET,
        "grantee_subject_id": GRANTEE,
        "record_state": "revoked",
        "revoked_at": 1_500,
        "revocation_reason": "owner recall",
    }
    payload.update(overrides)
    return live.store_revoke(conn, **payload)


def _row(conn: sqlite3.Connection, control_grant_id: str = "grant-1") -> tuple:
    found = conn.execute(
        """
        SELECT control_grant_id, asset_ref, grantee_subject_id,
               grantee_subject_type, grantor_subject_id, grantor_subject_type,
               control_scope, record_state, issued_at, expires_at, revoked_at,
               revocation_reason
        FROM live_control_grant
        WHERE control_grant_id = ?
        """,
        (control_grant_id,),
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


def test_a_grant_stores_the_grantee_and_not_a_balance() -> None:
    conn = _private()
    granted = _grant(
        conn, grantee_subject_type="service_principal", control_scope="operate"
    )
    assert granted == {
        "kind": "control_grant",
        "event": "control_granted",
        "control_grant_id": "grant-1",
        "asset_ref": ASSET,
        "grantee_subject_id": GRANTEE,
        "grantee_subject_type": "service_principal",
        "grantor_subject_id": GRANTOR,
        "grantor_subject_type": "canonical_identity",
        "control_scope": "operate",
        "record_state": "active",
        "issued_at": 1_000,
        "expires_at": 2_000,
        "asset_moved": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert granted["grantee_subject_id"] != granted["grantor_subject_id"]
    assert _row(conn) == (
        "grant-1",
        ASSET,
        GRANTEE,
        "service_principal",
        GRANTOR,
        "canonical_identity",
        "operate",
        "active",
        1_000,
        2_000,
        None,
        "",
    )
    assert _tables(conn) == ["live_control_grant"]
    columns = [
        info[1] for info in conn.execute("PRAGMA table_info(live_control_grant)")
    ]
    assert columns == COLUMNS
    for name in columns:
        for banned in ("lamport", "balance", "fee", "sol"):
            assert banned not in name


def test_an_open_ended_grant_stores_a_null_expiry() -> None:
    conn = _private()
    granted = _grant(conn, expires_at=None, control_scope="equip")
    assert granted["expires_at"] is None
    assert granted["record_state"] == "active"
    assert granted["asset_moved"] is False
    assert _row(conn)[7:] == ("active", 1_000, None, None, "")


def test_a_refused_grant_writes_nothing() -> None:
    conn = _private()
    try:
        _grant(conn, holds_sol=True)
    except grants.ControlGrantError as exc:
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
        ("possession_not_required", {"possession_required": True}),
        ("owner_unchanged", {"owner_changed": True}),
        ("stale_grant", {"asset_destroyed": True}),
        ("already_expired", {"issued_at": 2_000, "expires_at": 2_000}),
        ("bad_scope", {"control_scope": "sell"}),
        ("bad_state", {"record_state": "pending"}),
        ("id_missing", {"control_grant_id": ""}),
        ("bad_time", {"expires_at": "later"}),
    )
    for code, overrides in refused:
        try:
            _grant(conn, **overrides)
        except grants.ControlGrantError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_control_grant").fetchone()[0] == 0


def test_a_second_grant_does_not_rewrite() -> None:
    conn = _private()
    _grant(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _grant(conn, control_scope="administer", holds_sol=True)
    except grants.ControlGrantError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _grant(conn, asset_ref="lamp-2", grantee_subject_id=OTHER)
    except grants.ControlGrantError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert _row(conn)[1] == ASSET
    assert _row(conn)[2] == GRANTEE
    assert _row(conn)[6] == "use"
    assert _row(conn)[7] == "active"


def test_revoke_keeps_the_asset_and_the_grantor() -> None:
    conn = _private()
    _grant(conn)
    revoked = _revoke(conn)
    assert revoked == {
        "kind": "control_revoke",
        "event": "control_revoked",
        "control_grant_id": "grant-1",
        "asset_ref": ASSET,
        "grantee_subject_id": GRANTEE,
        "record_state": "revoked",
        "revoked_at": 1_500,
        "revocation_reason": "owner recall",
        "asset_moved": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert _row(conn) == (
        "grant-1",
        ASSET,
        GRANTEE,
        "local_actor",
        GRANTOR,
        "canonical_identity",
        "use",
        "revoked",
        1_000,
        2_000,
        1_500,
        "owner recall",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_control_grant").fetchone()[0] == 1


def test_an_expired_or_suspended_grant_can_be_revoked() -> None:
    conn = _private()
    _grant(conn, record_state="expired", issued_at=2_000, expires_at=2_000)
    expired = _revoke(conn, revocation_reason="term ended")
    assert expired["record_state"] == "revoked"
    assert expired["asset_moved"] is False
    assert _row(conn)[7] == "revoked"
    assert _row(conn)[10] == 1_500
    assert _row(conn)[11] == "term ended"
    _grant(
        conn,
        control_grant_id="grant-2",
        record_state="suspended",
        expires_at=None,
        control_scope="display",
    )
    suspended = _revoke(
        conn,
        control_grant_id="grant-2",
        revocation_reason="paused grant",
    )
    assert suspended["control_grant_id"] == "grant-2"
    assert _row(conn, "grant-2")[6:12] == (
        "display",
        "revoked",
        1_000,
        None,
        1_500,
        "paused grant",
    )
    assert _row(conn)[11] == "term ended"


def test_a_missing_revoke_does_not_create_the_table() -> None:
    conn = _private()
    try:
        _revoke(conn, holds_sol=True)
    except grants.ControlGrantError as exc:
        assert exc.code == "holds_sol"
    else:
        raise AssertionError("holds_sol")
    assert _tables(conn) == []
    try:
        _revoke(conn)
    except grants.ControlGrantError as exc:
        assert exc.code == "control_missing"
    else:
        raise AssertionError("control_missing")
    assert _tables(conn) == []

    live.ensure_schema(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _revoke(conn, control_grant_id="grant-9")
    except grants.ControlGrantError as exc:
        assert exc.code == "control_missing"
    else:
        raise AssertionError("control_missing")
    assert _dump(conn) == before
    assert conn.total_changes == changes
    assert conn.execute("SELECT COUNT(*) FROM live_control_grant").fetchone()[0] == 0


def test_a_second_revoke_and_a_mismatch_write_nothing() -> None:
    conn = _private()
    _grant(conn)
    _revoke(conn)
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _revoke(conn, holds_sol=True, revocation_reason="again")
    except grants.ControlGrantError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    try:
        _revoke(conn, asset_ref="lamp-2")
    except grants.ControlGrantError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes

    _grant(conn, control_grant_id="grant-2", control_scope="execute")
    stored = _dump(conn)
    stored_changes = conn.total_changes
    mismatched = (
        {"asset_ref": "lamp-2", "holds_sol": True},
        {"grantee_subject_id": OTHER, "holds_sol": True},
    )
    for overrides in mismatched:
        try:
            _revoke(conn, control_grant_id="grant-2", **overrides)
        except grants.ControlGrantError as exc:
            assert exc.code == "control_mismatch"
        else:
            raise AssertionError("control_mismatch")
        assert _dump(conn) == stored
        assert conn.total_changes == stored_changes
    assert _row(conn, "grant-2")[7] == "active"
    assert _row(conn, "grant-2")[10] is None
    assert _row(conn, "grant-2")[11] == ""


def test_a_refused_revoke_leaves_the_row() -> None:
    conn = _private()
    _grant(conn)
    before = _dump(conn)
    changes = conn.total_changes
    refused = (
        ("holds_sol", {"holds_sol": True}),
        ("server_balance", {"writes_balance": True}),
        ("asset_moved", {"asset_moved": True}),
        ("owner_unchanged", {"owner_changed": True}),
        ("reason_missing", {"revocation_reason": ""}),
        ("bad_state", {"record_state": "active"}),
        ("bad_time", {"revoked_at": True}),
    )
    for code, overrides in refused:
        try:
            _revoke(conn, **overrides)
        except grants.ControlGrantError as exc:
            assert exc.code == code
        else:
            raise AssertionError(code)
        assert _dump(conn) == before
        assert conn.total_changes == changes
    assert _row(conn)[7] == "active"
    assert _row(conn)[10] is None
    assert _row(conn)[11] == ""


def test_a_grant_recorded_revoked_is_not_revoked_again() -> None:
    conn = _private()
    granted = _grant(conn, record_state="revoked")
    assert granted["record_state"] == "revoked"
    assert granted["event"] == "control_granted"
    assert _row(conn)[7] == "revoked"
    assert _row(conn)[10] is None
    assert _row(conn)[11] == ""
    before = _dump(conn)
    changes = conn.total_changes
    try:
        _revoke(conn)
    except grants.ControlGrantError as exc:
        assert exc.code == "status_mismatch"
    else:
        raise AssertionError("status_mismatch")
    assert _dump(conn) == before
    assert conn.total_changes == changes


def test_two_grants_stay_separate() -> None:
    conn = _private()
    _grant(conn)
    second = _grant(
        conn,
        control_grant_id="grant-2",
        asset_ref="lamp-2",
        grantee_subject_id=OTHER,
        grantee_subject_type="canonical_identity",
        control_scope="administer",
        expires_at=None,
    )
    assert second["control_grant_id"] == "grant-2"
    assert second["asset_moved"] is False
    _revoke(conn)
    assert _row(conn)[7] == "revoked"
    assert _row(conn, "grant-2") == (
        "grant-2",
        "lamp-2",
        OTHER,
        "canonical_identity",
        GRANTOR,
        "canonical_identity",
        "administer",
        "active",
        1_000,
        None,
        None,
        "",
    )
    assert conn.execute("SELECT COUNT(*) FROM live_control_grant").fetchone()[0] == 2
