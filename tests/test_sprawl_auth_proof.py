"""Auth proof observation reads a bound proof and stores nothing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_auth_proof import ObservationError, check_auth_proof


def _args(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "login_id": "login-1",
        "session_token": "tok",
        "client_message_id": "msg-1",
        "participant_id": "part-1",
        "bound_login_id": "login-1",
        "bound_session_token": "tok",
        "bound_participant_id": "part-1",
    }
    payload.update(overrides)
    return payload


def test_accept() -> None:
    result = check_auth_proof(**_args())
    assert result == {
        "kind": "auth_proof",
        "readable": True,
        "stored": False,
        "proof_bound": True,
        "single_use": True,
        "participant_id": "part-1",
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    assert "session_token" not in result
    assert "bound_session_token" not in result
    rendered = repr(result)
    assert "tok" not in rendered
    assert "login-1:tok:msg-1" not in rendered


def test_proof_empty() -> None:
    cases = (
        ("login_id", ""),
        ("session_token", ""),
        ("client_message_id", ""),
        ("participant_id", ""),
        ("bound_login_id", ""),
        ("bound_session_token", ""),
        ("bound_participant_id", ""),
        ("login_id", None),
        ("session_token", 1),
        ("client_message_id", b"msg-1"),
    )
    for field, value in cases:
        with pytest.raises(ObservationError) as raised:
            check_auth_proof(**_args(**{field: value}))
        assert raised.value.code == "proof_empty"


def test_malformed_colon_in_part() -> None:
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(**_args(client_message_id="msg:1"))
    assert raised.value.code == "malformed"
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(**_args(login_id="log:in", bound_login_id="log:in"))
    assert raised.value.code == "malformed"
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(
            **_args(session_token="to:k", bound_session_token="to:k")
        )
    assert raised.value.code == "malformed"


def test_bad_binding() -> None:
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(**_args(bound_login_id="other-login"))
    assert raised.value.code == "bad_binding"
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(**_args(bound_session_token="other"))
    assert raised.value.code == "bad_binding"
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(**_args(bound_participant_id="other-part"))
    assert raised.value.code == "bad_binding"


def test_replayed() -> None:
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(**_args(), already_used=True)
    assert raised.value.code == "replayed"


def test_holds_sol() -> None:
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(**_args(), holds_sol=True)
    assert raised.value.code == "holds_sol"


def test_writes_balance() -> None:
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(**_args(), writes_balance=True)
    assert raised.value.code == "writes_balance"


def test_routes_sol() -> None:
    with pytest.raises(ObservationError) as raised:
        check_auth_proof(**_args(), routes_sol=True)
    assert raised.value.code == "routes_sol"


def test_positional_typeerror() -> None:
    with pytest.raises(TypeError):
        check_auth_proof(
            "login-1",
            "tok",
            "msg-1",
            "part-1",
            "login-1",
            "tok",
            "part-1",
        )


def test_prejoined_proof_rejected() -> None:
    with pytest.raises(TypeError):
        check_auth_proof(**_args(), proof="login-1:tok:msg-1")
