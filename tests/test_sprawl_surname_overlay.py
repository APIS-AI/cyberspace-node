import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_surname_overlay import (
    ObservationError,
    check_surname_overlay,
)


def _valid(**overrides):
    payload = {
        "first": "John",
        "last": "Smith",
        "overlay": "OpenAI",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_surname_overlay(**_valid(**overrides))
    assert caught.value.code == code


def test_john_smith_openai_overlay():
    result = check_surname_overlay(**_valid())
    assert result == {
        "kind": "surname_overlay",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": "John Smith",
        "canonical_name_key": "john smith",
        "presented": "John Smith OpenAI",
        "uniqueness_anchor": "canonical",
    }
    assert result["uniqueness_anchor"] != "OpenAI"
    assert "OpenAI" not in result["canonical_name_key"]
    assert result["canonical_name_display"] == "John Smith"


def test_bad_shape_empty_and_non_words():
    _expect("bad_shape", first="")
    _expect("bad_shape", last="")
    _expect("bad_shape", overlay="")
    _expect("bad_shape", first="John Smith")
    _expect("bad_shape", last="Smith-Jones")
    _expect("bad_shape", overlay="OpenAI2")
    _expect("bad_shape", first="Jöhn")
    _expect("bad_shape", overlay=None)
    _expect("bad_shape", last=" ")


def test_replaces_canonical():
    _expect("replaces_canonical", replaces_canonical=True)


def test_money_refusals():
    _expect("holds_sol", holds_sol=True)
    _expect("writes_balance", writes_balance=True)
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", replaces_canonical=1)
    _expect("dishonest_claim", holds_sol="yes")
    _expect("dishonest_claim", writes_balance=None)
    _expect("dishonest_claim", routes_sol=0)


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_surname_overlay("John", "Smith", "OpenAI")
