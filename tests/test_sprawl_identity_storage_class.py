"""Identity storage class is a label reading. It stores nothing and holds no key."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_identity_storage_class import (
    ObservationError,
    check_identity_storage_class,
)


def _read(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {"storage_class": "canonical"}
    payload.update(overrides)
    return check_identity_storage_class(**payload)


def test_canonical_class() -> None:
    assert _read() == {
        "kind": "identity_storage_class",
        "readable": True,
        "stored": False,
        "storage_class": "canonical",
        "local_only": False,
    }


def test_profile_class() -> None:
    assert _read(storage_class="profile") == {
        "kind": "identity_storage_class",
        "readable": True,
        "stored": False,
        "storage_class": "profile",
        "local_only": False,
    }


def test_private_key_class_is_local_only() -> None:
    assert _read(storage_class="private_key") == {
        "kind": "identity_storage_class",
        "readable": True,
        "stored": False,
        "storage_class": "private_key",
        "local_only": True,
    }


def _refuses(code: str, **overrides: object) -> None:
    with pytest.raises(ObservationError) as raised:
        _read(**overrides)
    assert raised.value.code == code


def test_bad_class() -> None:
    _refuses("bad_class", storage_class="display_name")


def test_private_key_material_refused() -> None:
    _refuses("private_key", includes_private_key=True)


def test_exposed() -> None:
    _refuses("exposed", exposed_through_room_api=True)


def test_room_read() -> None:
    _refuses("room_read", required_for_room_read=True)


def test_not_proof() -> None:
    _refuses("not_proof", storage_class="profile", used_as_proof=True)


def test_holds_sol() -> None:
    _refuses("holds_sol", holds_sol=True)


def test_writes_balance() -> None:
    _refuses("writes_balance", writes_balance=True)


def test_routes_sol() -> None:
    _refuses("routes_sol", routes_sol=True)


def test_non_bool_flag_is_dishonest_claim() -> None:
    _refuses("dishonest_claim", holds_sol=0)


def test_positional_call_raises_type_error() -> None:
    with pytest.raises(TypeError):
        check_identity_storage_class("canonical")
