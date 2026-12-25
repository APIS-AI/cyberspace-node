import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_vault_handoff import (
    ObservationError,
    check_vault_handoff,
)


def _valid(**overrides):
    payload = {
        "owner_id": "owner-1",
        "vault_id": "vault-1",
        "world_id": "world-1",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_vault_handoff(**_valid(**overrides))
    assert caught.value.code == code


def _success(**overrides):
    payload = _valid(**overrides)
    return {
        "kind": "vault_handoff",
        "readable": True,
        "stored": False,
        "ownership_stays": True,
        "home_stays": True,
        "owner_id": payload["owner_id"],
        "vault_id": payload["vault_id"],
        "world_id": payload["world_id"],
        "delegated": payload.get("delegated", "possession"),
    }


def test_delegated_while_session_live():
    for delegated in ("possession", "custody", "control", "payload_access"):
        result = check_vault_handoff(
            **_valid(
                delegated=delegated,
                session_ended=False,
                local_state_kept=True,
            )
        )
        assert result == _success(delegated=delegated)


def test_session_ended_releases_local_state():
    result = check_vault_handoff(
        **_valid(session_ended=True, local_state_kept=False)
    )
    assert result == _success()


def test_bad_owner():
    _expect("bad_owner", owner_id="")


def test_bad_vault():
    _expect("bad_vault", vault_id="")


def test_bad_world():
    _expect("bad_world", world_id="")


def test_bad_delegation():
    _expect("bad_delegation", delegated="ownership")


def test_ownership_move():
    _expect("ownership_move", ownership_moves=True)


def test_home_move():
    _expect("home_move", home_moves=True)


def test_local_state_kept():
    _expect("local_state_kept", session_ended=True, local_state_kept=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_vault_handoff("owner-1", "vault-1", "world-1")
