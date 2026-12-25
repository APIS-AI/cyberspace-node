import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_surname_catalog_entry import (
    ObservationError,
    check_surname_catalog_entry,
)


def _valid(**overrides):
    payload = {
        "surname_id": "surname-1",
        "surname_display": "Smith",
        "surname_key": "smith",
        "availability_mode": "public",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_surname_catalog_entry(**_valid(**overrides))
    assert caught.value.code == code


def test_public_new_registration():
    result = check_surname_catalog_entry(**_valid(claims_new_registration=True))
    assert result == {
        "kind": "surname_catalog_entry",
        "readable": True,
        "stored": False,
        "surname_id": "surname-1",
        "available_for_new": True,
        "is_balance": False,
        "existing_claim_stays": False,
    }


def test_reserved_new_registration_refused():
    _expect("not_public", availability_mode="reserved", claims_new_registration=True)


def test_premium_new_registration_refused():
    _expect("not_public", availability_mode="premium", claims_new_registration=True)


def test_retired_new_registration_refused():
    _expect(
        "not_public",
        availability_mode="retired",
        claims_new_registration=True,
        issued_to_identity_id="identity-9",
    )


def test_retired_existing_claim_stays():
    result = check_surname_catalog_entry(
        **_valid(
            availability_mode="retired",
            claims_new_registration=False,
            issued_to_identity_id="identity-9",
        )
    )
    assert result == {
        "kind": "surname_catalog_entry",
        "readable": True,
        "stored": False,
        "surname_id": "surname-1",
        "available_for_new": False,
        "is_balance": False,
        "existing_claim_stays": True,
    }


def test_premium_is_not_a_balance():
    result = check_surname_catalog_entry(**_valid(availability_mode="premium"))
    assert result["available_for_new"] is False
    assert result["is_balance"] is False
    assert result["stored"] is False
    assert result["existing_claim_stays"] is False


def test_bad_surname():
    _expect("bad_surname", surname_id="")


def test_bad_surname_type():
    _expect("bad_surname", surname_id=None)


def test_bad_display_empty():
    _expect("bad_display", surname_display="")


def test_bad_display_not_one_word():
    _expect("bad_display", surname_display="Van Smith")


def test_bad_display_not_ascii_letters():
    _expect("bad_display", surname_display="Smith2")
    _expect("bad_display", surname_display="Smith-Jones")
    _expect("bad_display", surname_display="José")


def test_bad_key():
    _expect("bad_key", surname_key="Smith")


def test_bad_availability():
    _expect("bad_availability", availability_mode="open")


def test_bad_issued():
    _expect("bad_issued", issued_to_identity_id="")
    _expect("bad_issued", issued_to_identity_id=9)


def test_holds_sol():
    _expect("holds_sol", availability_mode="premium", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance="no")
    _expect("dishonest_claim", routes_sol=None)
    _expect("dishonest_claim", claims_new_registration="yes")


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_surname_catalog_entry(
            "surname-1",
            "Smith",
            "smith",
            "public",
        )
