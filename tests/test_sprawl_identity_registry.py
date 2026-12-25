import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_identity_registry import (
    ObservationError,
    check_identity_registry,
)


def _valid(**overrides):
    payload = {
        "identity_id": "id-1",
        "public_key_ref": "pk-ref-1",
        "display_handle": "display-handle",
        "anonymity_mode": "public",
        "trust_origin": "local-trust",
        "name_is_proof": False,
        "includes_private_key": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_identity_registry(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted_public():
    result = check_identity_registry(**_valid())
    assert result == {
        "kind": "identity_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "identity_id": "id-1",
    }
    assert "private_key" not in result


def test_accepted_anonymous():
    result = check_identity_registry(
        **_valid(anonymity_mode="anonymous", identity_id="id-anon")
    )
    assert result == {
        "kind": "identity_registry",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "identity_id": "id-anon",
    }
    assert "private_key" not in result


def test_bad_identity():
    _expect("bad_identity", identity_id="")


def test_bad_identity_non_str():
    _expect("bad_identity", identity_id=None)


def test_bad_key_ref():
    _expect("bad_key_ref", public_key_ref="")


def test_bad_handle():
    _expect("bad_handle", display_handle="")


def test_bad_anonymity():
    _expect("bad_anonymity", anonymity_mode="secret")


def test_bad_trust():
    _expect("bad_trust", trust_origin="")


def test_name_as_proof():
    _expect("name_as_proof", name_is_proof=True)


def test_private_key():
    _expect("private_key", includes_private_key=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


@pytest.mark.parametrize(
    "field",
    [
        "name_is_proof",
        "includes_private_key",
        "holds_sol",
        "writes_balance",
        "routes_sol",
    ],
)
def test_dishonest_claim(field):
    _expect("dishonest_claim", **{field: "no"})


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_identity_registry(
            "id-1",
            "pk-ref-1",
            "display-handle",
            "public",
            "local-trust",
            False,
            False,
            False,
            False,
            False,
        )
