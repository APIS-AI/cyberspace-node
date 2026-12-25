import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_registry_key_storage import (
    ObservationError,
    check_registry_key_storage,
)


def _call(**overrides):
    kwargs = {
        "stores_identity": True,
        "stores_public_key": True,
        "stores_history": True,
        "stores_authority_grants": True,
        "stores_reserved_names": True,
        "stores_private_key": False,
        "stores_passphrase": False,
        "stores_wallet_secret": False,
    }
    kwargs.update(overrides)
    return check_registry_key_storage(**kwargs)


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        _call(**overrides)
    assert caught.value.code == code


def test_accept_registry_key_storage():
    assert _call() == {
        "kind": "registry_key_storage",
        "readable": True,
        "stored": False,
        "has_private": False,
    }


def test_missing_identity():
    _expect("missing_record", stores_identity=False)


def test_missing_public_key():
    _expect("missing_record", stores_public_key=False)


def test_missing_history():
    _expect("missing_record", stores_history=False)


def test_missing_authority_grants():
    _expect("missing_record", stores_authority_grants=False)


def test_missing_reserved_names():
    _expect("missing_record", stores_reserved_names=False)


def test_private_key():
    _expect("private_key", stores_private_key=True)


def test_passphrase():
    _expect("passphrase", stores_passphrase=True)


def test_wallet_secret():
    _expect("wallet_secret", stores_wallet_secret=True)


def test_bad_flag():
    _expect("bad_flag", stores_identity=1)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=None)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_registry_key_storage(True, True, True, True, True)
