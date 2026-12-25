"""Login challenge observation: one accept and every refusal."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_login_challenge import ObservationError, check_login_challenge


def _args(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "node_id": "node-1",
        "bound_node_id": "node-1",
        "nonce": "n1",
        "issued_at": 100,
        "expires_at": 200,
        "now": 150,
        "used": False,
    }
    payload.update(overrides)
    return payload


def _code(**overrides: object) -> str:
    with pytest.raises(ObservationError) as raised:
        check_login_challenge(**_args(**overrides))
    return raised.value.code


def test_accept() -> None:
    result = check_login_challenge(**_args())
    assert result == {
        "kind": "login_challenge",
        "readable": True,
        "stored": False,
        "signed": False,
        "token_issued": False,
        "single_use": True,
        "node_id": "node-1",
    }


def test_holds_sol() -> None:
    assert _code(holds_sol=True) == "holds_sol"


def test_writes_balance() -> None:
    assert _code(writes_balance=True) == "writes_balance"


def test_routes_sol() -> None:
    assert _code(routes_sol=True) == "routes_sol"


def test_dishonest_claim() -> None:
    assert _code(holds_sol=None) == "dishonest_claim"
    assert _code(writes_balance=1) == "dishonest_claim"
    assert _code(routes_sol="no") == "dishonest_claim"
    assert _code(holds_sol=0) == "dishonest_claim"


def test_missing_node() -> None:
    assert _code(node_id="") == "missing_node"
    assert _code(bound_node_id="") == "missing_node"
    assert _code(node_id=None) == "missing_node"
    assert _code(bound_node_id=None) == "missing_node"
    assert _code(node_id=1) == "missing_node"
    assert _code(bound_node_id=b"node-1") == "missing_node"


def test_missing_nonce() -> None:
    assert _code(nonce="") == "missing_nonce"
    assert _code(nonce=None) == "missing_nonce"
    assert _code(nonce=1) == "missing_nonce"


def test_bad_time() -> None:
    assert _code(issued_at=True) == "bad_time"
    assert _code(expires_at=True) == "bad_time"
    assert _code(now=True) == "bad_time"
    assert _code(issued_at=False) == "bad_time"
    assert _code(expires_at=100.0) == "bad_time"
    assert _code(now=None) == "bad_time"
    assert _code(issued_at="100") == "bad_time"


def test_missing_ttl() -> None:
    assert _code(issued_at=100, expires_at=100) == "missing_ttl"
    assert _code(issued_at=100, expires_at=90, now=50) == "missing_ttl"


def test_wrong_node() -> None:
    assert _code(bound_node_id="node-2") == "wrong_node"


def test_reused() -> None:
    assert _code(used=True) == "reused"


def test_expired() -> None:
    assert _code(now=200) == "expired"
    assert _code(now=201) == "expired"
    fresh = check_login_challenge(**_args(now=199))
    assert fresh["node_id"] == "node-1"
    assert fresh["readable"] is True


def test_ownership_unproven() -> None:
    assert _code(registry_owns_key=False) == "ownership_unproven"
    assert _code(registry_owns_key=None) == "ownership_unproven"
    assert _code(registry_owns_key=1) == "ownership_unproven"


def test_session_unproven() -> None:
    assert _code(node_owns_session=False) == "session_unproven"
    assert _code(node_owns_session=None) == "session_unproven"
    assert _code(node_owns_session=1) == "session_unproven"


def test_session_is_ownership() -> None:
    assert _code(session_is_ownership=True) == "session_is_ownership"


def test_positional_typeerror() -> None:
    with pytest.raises(TypeError):
        check_login_challenge("node-1", "n1", 100, 200, 150, "node-1")
