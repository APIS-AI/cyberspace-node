import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_name_registration import (
    ObservationError,
    check_name_registration,
)


def _expect(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_name_registration(**kwargs)
    assert caught.value.code == code


def test_alice_mercer_success():
    result = check_name_registration(display="Alice Mercer")
    assert result == {
        "kind": "name_registration",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "canonical_name_display": "Alice Mercer",
        "canonical_name_key": "alice mercer",
        "is_rename": False,
    }


def test_valid_rename_stays_unregistered():
    result = check_name_registration(display="Alice Mercer", is_rename=True)
    assert result == {
        "kind": "name_registration",
        "readable": True,
        "stored": False,
        "registered": False,
        "name_is_proof": False,
        "canonical_name_display": "Alice Mercer",
        "canonical_name_key": "alice mercer",
        "is_rename": True,
    }


def test_bad_shape_one_part():
    _expect("bad_shape", display="Alice")


def test_bad_shape_three_parts():
    _expect("bad_shape", display="Alice Beth Mercer")


def test_bad_shape_hyphen():
    _expect("bad_shape", display="Alice-Mercer")


def test_bad_shape_leading_space():
    _expect("bad_shape", display=" Alice Mercer")


def test_bad_shape_trailing_space_is_not_rewritten():
    _expect("bad_shape", display="Alice Mercer ")


def test_bad_shape_double_space_is_not_rewritten():
    _expect("bad_shape", display="Alice  Mercer")


def test_reserved_first_without_authority():
    _expect("reserved", display="Kimmy Mercer")
    _expect("reserved", display="kimmy mercer")
    _expect("reserved", display="Chad Stone")
    _expect("reserved", display="CHAD Stone")


def test_reserved_last_without_authority():
    _expect("reserved", display="Alice APIS")
    _expect("reserved", display="Alice apis")
    _expect("reserved", display="Alice Steward")
    _expect("reserved", display="Alice STEWARD")


def test_authority_success_kimmy_mercer():
    result = check_name_registration(display="Kimmy Mercer", authority=True)
    assert result["registered"] is False
    assert result["stored"] is False
    assert result["canonical_name_display"] == "Kimmy Mercer"
    assert result["canonical_name_key"] == "kimmy mercer"
    assert result["is_rename"] is False
    assert result["kind"] == "name_registration"
    assert result["readable"] is True
    assert result["name_is_proof"] is False


def test_surname_missing():
    _expect("surname_missing", display="Alice Mercer", surname_in_catalog=False)


def test_duplicate_case_insensitive_claim():
    _expect("duplicate", display="Mark Smith", already_taken=True)
    _expect("duplicate", display="mark smith", already_taken=True)


def test_rename_does_not_bypass_reserved_or_duplicate():
    _expect("reserved", display="Chad Stone", is_rename=True)
    _expect(
        "duplicate",
        display="Mark Smith",
        already_taken=True,
        is_rename=True,
    )


def test_deferred_filter():
    _expect("deferred_filter", display="Alice Mercer", filter_enforced=True)


def test_client_not_authority():
    _expect(
        "client_not_authority",
        display="Alice Mercer",
        client_filter_authoritative=True,
    )


def test_money_refusals():
    _expect("holds_sol", display="Alice Mercer", holds_sol=True)
    _expect("writes_balance", display="Alice Mercer", writes_balance=True)
    _expect("routes_sol", display="Alice Mercer", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", display="Alice Mercer", authority=1)
    _expect("dishonest_claim", display="Alice Mercer", surname_in_catalog="yes")
    _expect("dishonest_claim", display="Alice Mercer", already_taken=0)
    _expect("dishonest_claim", display="Alice Mercer", is_rename=None)
    _expect("dishonest_claim", display="Alice Mercer", filter_enforced="true")
    _expect("dishonest_claim", display="Alice Mercer", client_filter_authoritative=1)
    _expect("dishonest_claim", display="Alice Mercer", holds_sol="yes")
    _expect("dishonest_claim", display="Alice Mercer", writes_balance="no")
    _expect("dishonest_claim", display="Alice Mercer", routes_sol=None)


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_name_registration("Alice Mercer")
