"""Tests for runtime avatar observation.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Avatars.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_avatar import ObservationError, check_runtime_avatar


def test_accept_local_presentation() -> None:
    assert check_runtime_avatar(claim="local_presentation") == {
        "accepted": True,
        "claim": "local_presentation",
    }


def test_accept_accountable_identity() -> None:
    assert check_runtime_avatar(claim="accountable_identity") == {
        "accepted": True,
        "claim": "accountable_identity",
    }


def test_accept_control_without_ownership() -> None:
    assert check_runtime_avatar(claim="control_without_ownership") == {
        "accepted": True,
        "claim": "control_without_ownership",
    }


def test_accept_inventory_separate() -> None:
    assert check_runtime_avatar(claim="inventory_separate") == {
        "accepted": True,
        "claim": "inventory_separate",
    }


def test_accept_grant_revocable() -> None:
    assert check_runtime_avatar(claim="grant_revocable") == {
        "accepted": True,
        "claim": "grant_revocable",
    }


def test_refuse_canonical_identity() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_avatar(claim="canonical_identity")
    assert raised.value.code == "not_identity"


def test_refuse_default_avatar() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_avatar(claim="default_avatar")
    assert raised.value.code == "not_default"


def test_refuse_hide_actor() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_avatar(claim="hide_actor")
    assert raised.value.code == "actor_hidden"


def test_refuse_control_is_ownership() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_avatar(claim="control_is_ownership")
    assert raised.value.code == "ownership_unchanged"


def test_refuse_grant_reassigns_identity() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_avatar(claim="grant_reassigns_identity")
    assert raised.value.code == "not_reassignment"


def test_claim_unknown_shield() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_avatar(claim="shield")
    assert raised.value.code == "claim_unknown"


def test_claim_missing_empty() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_avatar(claim="")
    assert raised.value.code == "claim_missing"


def test_claim_missing_none() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_avatar(claim=None)  # type: ignore[arg-type]
    assert raised.value.code == "claim_missing"


def test_positional_claim_type_error() -> None:
    with pytest.raises(TypeError):
        check_runtime_avatar("local_presentation")  # type: ignore[misc]
