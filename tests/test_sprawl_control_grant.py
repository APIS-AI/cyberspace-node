from __future__ import annotations

import sys
from pathlib import Path


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_control_grant as grants


GRANTOR = "owner-1"
GRANTEE = "actor-2"
ASSET = "lamp-1"
GRANT = "grant-1"


def _grant(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "control_grant_id": GRANT,
        "asset_ref": ASSET,
        "grantee_subject_id": GRANTEE,
        "grantee_subject_type": "local_actor",
        "grantor_subject_id": GRANTOR,
        "grantor_subject_type": "canonical_identity",
        "control_scope": "use",
        "record_state": "active",
        "issued_at": 1_000,
        "expires_at": 2_000,
        "possession_required": False,
        "owner_changed": False,
        "asset_destroyed": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    body.update(overrides)
    return grants.check_control_grant(**body)  # type: ignore[arg-type]


def _revoke(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "control_grant_id": GRANT,
        "asset_ref": ASSET,
        "grantee_subject_id": GRANTEE,
        "record_state": "revoked",
        "revoked_at": 1_500,
        "revocation_reason": "owner recall",
        "asset_moved": False,
        "owner_changed": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    body.update(overrides)
    return grants.check_control_revoke(**body)  # type: ignore[arg-type]


def _refuses_grant(code: str, **overrides: object) -> None:
    try:
        _grant(**overrides)
    except grants.ControlGrantError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def _refuses_revoke(code: str, **overrides: object) -> None:
    try:
        _revoke(**overrides)
    except grants.ControlGrantError as exc:
        assert exc.code == code
    else:
        raise AssertionError(code)


def test_grant_without_possession_is_not_ownership() -> None:
    granted = _grant()
    assert granted == {
        "kind": "control_grant",
        "event": "control_granted",
        "control_grant_id": GRANT,
        "asset_ref": ASSET,
        "grantee_subject_id": GRANTEE,
        "grantee_subject_type": "local_actor",
        "grantor_subject_id": GRANTOR,
        "grantor_subject_type": "canonical_identity",
        "control_scope": "use",
        "record_state": "active",
        "issued_at": 1_000,
        "expires_at": 2_000,
        "asset_moved": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert granted["grantee_subject_id"] != granted["grantor_subject_id"]
    assert granted["asset_moved"] is False
    open_ended = _grant(expires_at=None, control_scope="equip")
    assert open_ended["expires_at"] is None
    assert open_ended["record_state"] == "active"
    for scope in ("equip", "use", "execute", "display", "operate", "administer"):
        assert _grant(control_scope=scope)["control_scope"] == scope
    for subject_type in ("canonical_identity", "local_actor", "service_principal"):
        seen = _grant(grantee_subject_type=subject_type, grantor_subject_type=subject_type)
        assert seen["grantee_subject_type"] == subject_type
        assert seen["grantor_subject_type"] == subject_type
    same = _grant(grantee_subject_id=GRANTOR)
    assert same["grantee_subject_id"] == same["grantor_subject_id"]
    _refuses_grant("possession_not_required", possession_required=True)
    _refuses_grant("owner_unchanged", owner_changed=True)
    _refuses_grant("id_missing", control_grant_id="")
    _refuses_grant("id_missing", asset_ref="")
    _refuses_grant("id_missing", grantee_subject_id="")
    _refuses_grant("id_missing", grantor_subject_id="")
    _refuses_grant("bad_subject_type", grantee_subject_type="wallet")
    _refuses_grant("bad_subject_type", grantor_subject_type="")
    _refuses_grant("bad_scope", control_scope="sell")
    _refuses_grant("bad_state", record_state="pending")
    _refuses_grant("bad_time", issued_at=True)
    _refuses_grant("bad_time", expires_at="later")


def test_a_second_grant_is_separate() -> None:
    first = _grant(control_grant_id="grant-1", control_scope="display")
    second = _grant(control_grant_id="grant-2", control_scope="administer")
    assert first["control_grant_id"] == "grant-1"
    assert second["control_grant_id"] == "grant-2"
    assert first["event"] == "control_granted"
    assert second["event"] == "control_granted"
    assert first["asset_moved"] is False
    assert second["asset_moved"] is False
    again = _grant(control_grant_id="grant-1")
    assert again["control_grant_id"] == "grant-1"


def test_active_grant_past_expiry_is_refused_and_expired_stays_visible() -> None:
    _refuses_grant("already_expired", issued_at=2_000, expires_at=2_000)
    _refuses_grant("already_expired", issued_at=2_001, expires_at=2_000)
    expired = _grant(record_state="expired", issued_at=2_000, expires_at=2_000)
    assert expired["record_state"] == "expired"
    assert expired["control_grant_id"] == GRANT
    assert expired["kind"] == "control_grant"
    assert expired["asset_moved"] is False
    suspended = _grant(record_state="suspended", expires_at=None)
    assert suspended["record_state"] == "suspended"
    revoked = _grant(record_state="revoked")
    assert revoked["control_grant_id"] == GRANT
    assert revoked["record_state"] == "revoked"


def test_a_grant_on_a_destroyed_asset_is_stale() -> None:
    _refuses_grant("stale_grant", asset_destroyed=True)
    _refuses_grant("stale_grant", asset_destroyed=1)


def test_revoke_does_not_move_the_asset() -> None:
    revoked = _revoke()
    assert revoked == {
        "kind": "control_revoke",
        "event": "control_revoked",
        "control_grant_id": GRANT,
        "asset_ref": ASSET,
        "grantee_subject_id": GRANTEE,
        "record_state": "revoked",
        "revoked_at": 1_500,
        "revocation_reason": "owner recall",
        "asset_moved": False,
        "holds_sol": False,
        "writes_balance": False,
    }
    assert revoked["control_grant_id"] == GRANT
    assert revoked["asset_moved"] is False
    _refuses_revoke("asset_moved", asset_moved=True)
    _refuses_revoke("owner_unchanged", owner_changed=True)
    _refuses_revoke("reason_missing", revocation_reason="")
    _refuses_revoke("reason_missing", revocation_reason=None)
    _refuses_revoke("bad_state", record_state="active")
    _refuses_revoke("bad_state", record_state="expired")
    _refuses_revoke("bad_time", revoked_at=True)
    _refuses_revoke("id_missing", control_grant_id="")


def test_balance_refusals() -> None:
    _refuses_grant("holds_sol", holds_sol=True)
    _refuses_grant("server_balance", writes_balance=True)
    _refuses_grant("holds_sol", holds_sol=1)
    _refuses_grant("server_balance", writes_balance=1)
    _refuses_revoke("holds_sol", holds_sol=True)
    _refuses_revoke("server_balance", writes_balance=True)
    _refuses_revoke("holds_sol", holds_sol=1)
    _refuses_revoke("server_balance", writes_balance=1)


def test_calls_are_keyword_only_and_the_module_writes_nothing() -> None:
    try:
        grants.check_control_grant(GRANT, ASSET)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("keyword-only")
    try:
        grants.check_control_revoke(GRANT)  # type: ignore[misc]
    except TypeError:
        pass
    else:
        raise AssertionError("keyword-only")
    source = (NODE / "src" / "sprawl_control_grant.py").read_text(encoding="utf-8")
    lowered = source.lower()
    assert "sqlite" not in lowered
    assert "insert" not in lowered
    assert "open(" not in lowered
    assert "import sprawl_" not in lowered
    assert "from sprawl_" not in lowered
    assert "import solana" not in lowered
    assert "from solana" not in lowered
