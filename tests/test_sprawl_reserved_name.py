import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_reserved_name import (
    ObservationError,
    check_reserved_name,
)


def _expect(code, **kwargs):
    with pytest.raises(ObservationError) as caught:
        check_reserved_name(**kwargs)
    assert caught.value.code == code


def test_ordinary_name():
    result = check_reserved_name(first="Alice", last="Mercer")
    assert result == {
        "kind": "reserved_name",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "reserved": False,
        "authority_assigned": False,
    }


def test_reserved_first_kimmy():
    _expect("reserved", first="Kimmy", last="Mercer")


def test_reserved_first_chad():
    _expect("reserved", first="Chad", last="Mercer")


def test_reserved_last_apis():
    _expect("reserved", first="Alice", last="APIS")


def test_reserved_last_steward():
    _expect("reserved", first="Alice", last="Steward")


@pytest.mark.parametrize(
    "first,last",
    [
        ("kimmy", "Mercer"),
        ("KIMMY", "Mercer"),
        ("cHaD", "Mercer"),
        ("Alice", "apis"),
        ("Alice", "Apis"),
        ("Alice", "steward"),
        ("Alice", "STEWARD"),
    ],
)
def test_reserved_case_variants(first, last):
    _expect("reserved", first=first, last=last)


def test_authority_assigns_reserved_name():
    result = check_reserved_name(first="Kimmy", last="APIS", authority=True)
    assert result == {
        "kind": "reserved_name",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "reserved": True,
        "authority_assigned": True,
    }


def test_authority_assigns_other_reserved_pair():
    result = check_reserved_name(first="Chad", last="Steward", authority=True)
    assert result["reserved"] is True
    assert result["authority_assigned"] is True
    assert result["stored"] is False
    assert result["name_is_proof"] is False


def test_authority_unreserved_name():
    result = check_reserved_name(first="Alice", last="Mercer", authority=True)
    assert result["reserved"] is False
    assert result["authority_assigned"] is False
    assert result["kind"] == "reserved_name"
    assert result["readable"] is True
    assert result["stored"] is False
    assert result["name_is_proof"] is False


@pytest.mark.parametrize(
    "first,last",
    [
        ("", "Mercer"),
        ("Alice", ""),
        ("", ""),
        ("Alice1", "Mercer"),
        ("Alice", "Mercer2"),
        ("Ali ce", "Mercer"),
        ("Alice", "Mer-cer"),
        (None, "Mercer"),
        ("Alice", None),
        (1, "Mercer"),
        ("Emile", ""),
        ("Alice", "O Neal"),
    ],
)
def test_bad_shape(first, last):
    _expect("bad_shape", first=first, last=last)


def test_holds_sol():
    _expect("holds_sol", first="Alice", last="Mercer", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", first="Alice", last="Mercer", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", first="Alice", last="Mercer", routes_sol=True)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"authority": "yes"},
        {"authority": 1},
        {"holds_sol": 1},
        {"holds_sol": "true"},
        {"writes_balance": None},
        {"writes_balance": 0},
        {"routes_sol": "no"},
        {"routes_sol": 1},
    ],
)
def test_dishonest_claim(kwargs):
    _expect("dishonest_claim", first="Alice", last="Mercer", **kwargs)


def test_positional_raises_type_error():
    with pytest.raises(TypeError):
        check_reserved_name("Alice", "Mercer")
