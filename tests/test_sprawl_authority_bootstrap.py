"""Authority bootstrap observation tests."""

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_authority_bootstrap import ObservationError, check_authority_bootstrap


def _accept(**overrides):
    claim = {
        "authority_identity": "Kimmy",
        "surname": "APIS",
        "ordinary_participant": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    claim.update(overrides)
    return check_authority_bootstrap(**claim)


def _code(**overrides):
    with pytest.raises(ObservationError) as caught:
        _accept(**overrides)
    return caught.value.code


def _expected(authority_identity):
    return {
        "kind": "authority_bootstrap",
        "readable": True,
        "stored": False,
        "stricter_than_participant": True,
        "authority_identity": authority_identity,
        "surname": "APIS",
    }


def test_accept_kimmy():
    assert _accept(authority_identity="Kimmy") == _expected("Kimmy")


def test_accept_chad():
    assert _accept(authority_identity="Chad") == _expected("Chad")


def test_default_surname_is_apis():
    assert check_authority_bootstrap(authority_identity="Chad") == _expected("Chad")


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_sol_refusal(flag):
    assert _code(**{flag: True}) == flag


@pytest.mark.parametrize(
    "authority_identity",
    ["kimmy", "chad", "Claude", "APIS", "", None, "Kimmy APIS", "Kimmy ", 1],
)
def test_not_authority(authority_identity):
    assert _code(authority_identity=authority_identity) == "not_authority"


@pytest.mark.parametrize("surname", ["apis", "Apis", "API", "", None, "APIS ", "Kimmy"])
def test_bad_surname(surname):
    assert _code(surname=surname) == "bad_surname"


def test_ordinary_key():
    assert _code(ordinary_participant=True) == "ordinary_key"
    assert _code(authority_identity="Chad", ordinary_participant=True) == "ordinary_key"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
@pytest.mark.parametrize("value", [None, 1, 0, "", "yes"])
def test_dishonest_claim(flag, value):
    assert _code(**{flag: value}) == "dishonest_claim"


def test_check_order():
    assert (
        _code(
            holds_sol=True,
            authority_identity="nope",
            surname="nope",
            ordinary_participant=True,
        )
        == "holds_sol"
    )
    assert _code(writes_balance=True, routes_sol=True, authority_identity="nope") == "writes_balance"
    assert _code(routes_sol=True, authority_identity="nope", surname="nope") == "routes_sol"
    assert (
        _code(
            holds_sol=1,
            authority_identity="nope",
            surname="nope",
            ordinary_participant=True,
        )
        == "dishonest_claim"
    )
    assert _code(authority_identity="nope", surname="nope", ordinary_participant=True) == "not_authority"
    assert _code(surname="nope", ordinary_participant=True) == "bad_surname"


def test_positional_call_raises_typeerror():
    with pytest.raises(TypeError):
        check_authority_bootstrap("Kimmy")


def test_module_has_no_imports():
    source = Path(__file__).resolve().parents[1].joinpath("sprawl_authority_bootstrap.py").read_text()
    tree = ast.parse(source)
    imports = [node for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))]
    assert imports == []
