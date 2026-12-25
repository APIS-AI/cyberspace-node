from __future__ import annotations

import sys
from pathlib import Path

import pytest


NODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(NODE / "src"))

import sprawl_envelope_body as body


def _accepted(**overrides: object) -> dict[str, object]:
    seen: dict[str, object] = {
        "kind": "opaque_body",
        "readable": True,
        "stored": False,
        "opaque": True,
        "fields_preserved": True,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    reason = overrides.get("reason")
    if overrides.get("interpreted") is True:
        seen = {
            "kind": "opaque_body",
            "readable": True,
            "stored": False,
            "opaque": True,
            "fields_preserved": True,
            "reason": reason,
            "limited_to": reason,
            "holds_sol": False,
            "writes_balance": False,
            "routes_sol": False,
        }
    return seen


def _refuses(code: str, **overrides: object) -> None:
    with pytest.raises(body.ObservationError) as caught:
        body.check_opaque_body(**overrides)
    assert caught.value.code == code
    assert str(caught.value) == code


def test_opaque_accept() -> None:
    assert body.check_opaque_body() == _accepted()
    assert body.check_opaque_body(interpreted=False, reason=None) == _accepted()


@pytest.mark.parametrize("reason", ["auth", "routing", "registry", "lock"])
def test_accept_allowed_reason(reason: str) -> None:
    seen = body.check_opaque_body(interpreted=True, reason=reason)
    assert seen == _accepted(interpreted=True, reason=reason)
    assert seen["reason"] == reason
    assert seen["limited_to"] == reason


@pytest.mark.parametrize("reason", [None, "meaning", ""])
def test_body_interpreted(reason: str | None) -> None:
    _refuses("body_interpreted", interpreted=True, reason=reason)


def test_field_dropped() -> None:
    _refuses("field_dropped", unknown_field_dropped=True)


def test_kind_fatal() -> None:
    _refuses("kind_fatal", unknown_kind_fatal=True)
    assert body.check_opaque_body(unknown_kind_fatal=False) == _accepted()


def test_renderer() -> None:
    _refuses("renderer", names_renderer=True)


def test_raw_media() -> None:
    _refuses("raw_media", names_media=True)


def test_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _refuses("routes_sol", routes_sol=True)


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        body.check_opaque_body(True)  # type: ignore[misc]
