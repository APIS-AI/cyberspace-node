"""Relay service observation reads a record and stores nothing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_relay_service import ObservationError, check_relay_service

_PUBLIC_KEY = "pk-do-not-echo"


def _args(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "relay_id": "relay-1",
        "relay_name": "North Relay",
        "relay_key_id": "key-1",
        "public_key": _PUBLIC_KEY,
        "status": "active",
        "geographic_region": "us-east",
        "software_version": "1.0.0",
        "health_url": "https://relay.example/health",
        "operator_contact": "ops@example",
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-02T00:00:00Z",
        "qualification_mode": "official",
    }
    payload.update(overrides)
    return payload


def _expected(mode: str, relay_id: str = "relay-1") -> dict[str, object]:
    public = mode in ("official", "community")
    return {
        "kind": "relay_service",
        "readable": True,
        "stored": False,
        "qualified": public,
        "public_listing": public,
        "relay_id": relay_id,
        "qualification_mode": mode,
    }


def _assert_no_key(result: dict[str, object]) -> None:
    assert "public_key" not in result
    assert _PUBLIC_KEY not in repr(result)


@pytest.mark.parametrize(
    "mode",
    ("official", "community", "private", "delisted"),
)
def test_qualification_mode(mode: str) -> None:
    result = check_relay_service(**_args(qualification_mode=mode))
    assert result == _expected(mode)
    _assert_no_key(result)


def test_field_missing() -> None:
    fields = (
        "relay_id",
        "relay_name",
        "relay_key_id",
        "public_key",
        "status",
        "geographic_region",
        "software_version",
        "health_url",
        "operator_contact",
        "created_at",
        "updated_at",
    )
    bad_values = ("", None, 1, b"x")
    for field in fields:
        for value in bad_values:
            with pytest.raises(ObservationError) as raised:
                check_relay_service(**_args(**{field: value}))
            assert raised.value.code == "field_missing"


def test_bad_qualification() -> None:
    for value in ("", None, "Official", "plugin", 1, " "):
        with pytest.raises(ObservationError) as raised:
            check_relay_service(**_args(qualification_mode=value))
        assert raised.value.code == "bad_qualification"


def test_requires_social_identity() -> None:
    with pytest.raises(ObservationError) as raised:
        check_relay_service(**_args(), requires_social_identity=True)
    assert raised.value.code == "social_identity"


def test_service_identity_is_social() -> None:
    with pytest.raises(ObservationError) as raised:
        check_relay_service(**_args(), service_identity_is_social=True)
    assert raised.value.code == "social_identity"


def test_issues_identity() -> None:
    with pytest.raises(ObservationError) as raised:
        check_relay_service(**_args(), issues_identity=True)
    assert raised.value.code == "issues_identity"


def test_holds_sol() -> None:
    with pytest.raises(ObservationError) as raised:
        check_relay_service(**_args(), holds_sol=True)
    assert raised.value.code == "holds_sol"


def test_writes_balance() -> None:
    with pytest.raises(ObservationError) as raised:
        check_relay_service(**_args(), writes_balance=True)
    assert raised.value.code == "writes_balance"


def test_routes_sol() -> None:
    with pytest.raises(ObservationError) as raised:
        check_relay_service(**_args(), routes_sol=True)
    assert raised.value.code == "routes_sol"


def test_stores_key() -> None:
    with pytest.raises(ObservationError) as raised:
        check_relay_service(**_args(), stores_key=True)
    assert raised.value.code == "stores_key"


def test_positional_typeerror() -> None:
    with pytest.raises(TypeError):
        check_relay_service(
            "relay-1",
            "North Relay",
            "key-1",
            _PUBLIC_KEY,
            "active",
            "us-east",
            "1.0.0",
            "https://relay.example/health",
            "ops@example",
            "2026-01-01T00:00:00Z",
            "2026-01-02T00:00:00Z",
            "official",
        )
