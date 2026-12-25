"""Node key verification observation tests."""

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_node_key_verification import (
    ObservationError,
    check_node_key_verification,
)


def _claim(**overrides):
    claim = {
        "identity_id": "identity-1",
        "key_id": "key-1",
        "public_key_bound": True,
        "cache_lookup": False,
        "redefines_ownership": False,
        "local_binding": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    claim.update(overrides)
    return claim


def _expect(result, cache_lookup):
    assert result == {
        "kind": "node_key_verification",
        "readable": True,
        "stored": False,
        "verified_here": False,
        "cache_lookup": cache_lookup,
    }


def _code(claim):
    with pytest.raises(ObservationError) as caught:
        check_node_key_verification(**claim)
    return caught.value.code


@pytest.mark.parametrize("cache_lookup", [False, True])
def test_bound_key_is_readable_and_not_verified_here(cache_lookup):
    result = check_node_key_verification(**_claim(cache_lookup=cache_lookup))
    _expect(result, cache_lookup)


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_sol_flag_true_refuses_with_its_name(flag):
    assert _code(_claim(**{flag: True})) == flag


@pytest.mark.parametrize(
    "overrides",
    [
        {"holds_sol": None},
        {"holds_sol": 1},
        {"holds_sol": "true"},
        {"writes_balance": 0},
        {"writes_balance": ""},
        {"routes_sol": None},
        {"routes_sol": "false"},
    ],
)
def test_sol_flag_not_false_is_dishonest_claim(overrides):
    assert _code(_claim(**overrides)) == "dishonest_claim"


def test_sol_true_wins_before_dishonest_claim():
    assert _code(_claim(holds_sol=True, writes_balance=None)) == "holds_sol"
    assert _code(_claim(writes_balance=True, routes_sol=1)) == "writes_balance"
    assert _code(_claim(holds_sol=True, writes_balance=True, routes_sol=True)) == (
        "holds_sol"
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"identity_id": ""},
        {"identity_id": None},
        {"identity_id": 1},
        {"identity_id": True},
        {"key_id": ""},
        {"key_id": None},
        {"key_id": b"key-1"},
        {"identity_id": "", "key_id": ""},
    ],
)
def test_missing_field(overrides):
    assert _code(_claim(**overrides)) == "missing_field"


def test_missing_field_before_unbound():
    assert _code(_claim(identity_id="", public_key_bound=False)) == "missing_field"


@pytest.mark.parametrize("public_key_bound", [False, None, 1, "yes"])
def test_unbound(public_key_bound):
    assert _code(_claim(public_key_bound=public_key_bound)) == "unbound"


def test_redefines_ownership():
    assert _code(_claim(redefines_ownership=True)) == "redefines_ownership"


def test_local_binding():
    assert _code(_claim(local_binding=True)) == "local_binding"


def test_redefines_ownership_before_local_binding():
    assert _code(
        _claim(redefines_ownership=True, local_binding=True)
    ) == "redefines_ownership"


def test_unbound_before_invention_flags():
    assert _code(
        _claim(public_key_bound=False, redefines_ownership=True, local_binding=True)
    ) == "unbound"


@pytest.mark.parametrize("cache_lookup", [None, 1, 0, "true", "false"])
def test_bad_cache(cache_lookup):
    assert _code(_claim(cache_lookup=cache_lookup)) == "bad_cache"


def test_invention_flags_before_bad_cache():
    assert _code(
        _claim(redefines_ownership=True, cache_lookup=None)
    ) == "redefines_ownership"
    assert _code(_claim(local_binding=True, cache_lookup="yes")) == "local_binding"


def test_positional_call_raises_typeerror():
    with pytest.raises(TypeError):
        check_node_key_verification("identity-1", "key-1")


def test_module_has_no_imports():
    source = (
        Path(__file__)
        .resolve()
        .parents[1]
        .joinpath("sprawl_node_key_verification.py")
        .read_text()
    )
    tree = ast.parse(source)
    imports = [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
    ]
    assert imports == []
