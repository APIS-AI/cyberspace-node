"""Observation checks for a relay session record. Nothing is opened or stored."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_relay_session import ObservationError, check_relay_session

_URL = "https://node.example/sprawl"
_IDENTITY = "canon-identity-1"


def _args(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "relay_session_id": "sess-1",
        "relay_id": "relay-1",
        "destination_node_id": "node-1",
        "destination_node_url": _URL,
        "client_mode": "direct",
        "status": "open",
        "lease_started_at": "2026-10-07T00:00:00Z",
        "lease_expires_at": "2026-10-07T01:00:00Z",
        "last_activity_at": "2026-10-07T00:10:00Z",
        "identity_id": None,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return payload


def _expect(code: str, **overrides: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_relay_session(**_args(**overrides))
    assert caught.value.code == code
    assert str(caught.value) == code


def _expected(client_mode: str) -> dict[str, object]:
    return {
        "kind": "relay_session",
        "readable": True,
        "stored": False,
        "relay_session_id": "sess-1",
        "relay_id": "relay-1",
        "destination_node_id": "node-1",
        "client_mode": client_mode,
    }


def test_direct_mode() -> None:
    result = check_relay_session(**_args(client_mode="direct"))
    assert result == _expected("direct")
    assert "destination_node_url" not in result
    assert _URL not in repr(result)
    assert "identity_id" not in result


def test_single_hop_mode() -> None:
    result = check_relay_session(**_args(client_mode="single_hop"))
    assert result == _expected("single_hop")
    assert "destination_node_url" not in result
    assert _URL not in repr(result)


def test_blind_single_hop_mode() -> None:
    result = check_relay_session(**_args(client_mode="blind_single_hop", identity_id=None))
    assert result == _expected("blind_single_hop")
    assert "identity_id" not in result
    assert "destination_node_url" not in result
    assert _URL not in repr(result)


def test_direct_and_single_hop_accept_identity_without_echo() -> None:
    for mode in ("direct", "single_hop"):
        result = check_relay_session(**_args(client_mode=mode, identity_id=_IDENTITY))
        assert result == _expected(mode)
        assert "identity_id" not in result
        assert _IDENTITY not in repr(result)
        assert _URL not in repr(result)


def test_modes_may_omit_identity_id() -> None:
    for mode in ("direct", "single_hop", "blind_single_hop"):
        payload = _args(client_mode=mode)
        del payload["identity_id"]
        result = check_relay_session(**payload)
        assert result == _expected(mode)
        assert "identity_id" not in result


def test_blind_empty_identity_is_not_visible() -> None:
    result = check_relay_session(**_args(client_mode="blind_single_hop", identity_id=""))
    assert result == _expected("blind_single_hop")
    assert "identity_id" not in result


def test_blind_identity_visible() -> None:
    _expect("identity_visible", client_mode="blind_single_hop", identity_id=_IDENTITY)


@pytest.mark.parametrize(
    "field",
    [
        "relay_session_id",
        "relay_id",
        "destination_node_id",
        "destination_node_url",
        "status",
        "lease_started_at",
        "lease_expires_at",
        "last_activity_at",
    ],
)
@pytest.mark.parametrize("bad", ["", None, 0, b"x"])
def test_field_missing(field: str, bad: object) -> None:
    _expect("field_missing", **{field: bad})


@pytest.mark.parametrize("bad", ["", None, "multi_hop", "blind", "DIRECT", 1, ["direct"]])
def test_bad_mode(bad: object) -> None:
    _expect("bad_mode", client_mode=bad)


def test_holds_sol() -> None:
    _expect("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _expect("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _expect("routes_sol", routes_sol=True)


def test_positional_call_raises_type_error() -> None:
    with pytest.raises(TypeError):
        check_relay_session(
            "sess-1",
            "relay-1",
            "node-1",
            _URL,
            "direct",
            "open",
            "2026-10-07T00:00:00Z",
            "2026-10-07T01:00:00Z",
            "2026-10-07T00:10:00Z",
        )


def test_module_imports_no_sprawl_or_runtime() -> None:
    source = (NODE_DIR / "src" / "sprawl_relay_session.py").read_text(encoding="utf-8")
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("import ") or stripped.startswith("from "):
            assert "sprawl_" not in stripped
            assert "solana" not in stripped.lower()
            assert "node_runtime" not in stripped
