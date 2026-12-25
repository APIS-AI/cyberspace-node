import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_alh_identity import ObservationError, check_alh_identity


def _valid(**overrides):
    payload = {
        "manifest_hash": "manifest-hash",
        "portable_hash": "portable-hash",
        "backend_hash": "backend-hash",
        "creator_key_id": "creator-key",
        "bundle_version": "1",
        "presented": True,
        "executed": False,
        "rejected": False,
        "revoked": False,
        "scope": "manifest",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_alh_identity(**_valid(**overrides))
    assert caught.value.code == code


def _accepted(scope):
    result = check_alh_identity(
        **_valid(
            presented=True,
            executed=False,
            rejected=False,
            revoked=False,
            scope=scope,
        )
    )
    assert result == {
        "kind": "alh_identity",
        "readable": True,
        "stored": False,
        "answered": True,
        "revoked": False,
        "scope": scope,
        "manifest_hash": "manifest-hash",
    }


def test_accept_manifest():
    _accepted("manifest")


def test_accept_creator_key():
    _accepted("creator_key")


def test_accept_backend():
    _accepted("backend")


def test_accept_family():
    _accepted("family")


def test_bad_identity():
    _expect("bad_identity", manifest_hash="")


def test_no_artifact():
    _expect("no_artifact", presented=False, executed=False, rejected=False)


def test_bad_scope():
    _expect("bad_scope", scope="missing")


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", presented=1)


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_alh_identity(
            "manifest-hash",
            "portable-hash",
            "backend-hash",
            "creator-key",
            "1",
            True,
            False,
            False,
            False,
            "manifest",
        )
