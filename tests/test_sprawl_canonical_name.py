import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_canonical_name import (
    ObservationError,
    check_canonical_name,
)


def test_case_variants_share_one_key():
    displays = ("Mark Smith", "mark smith", "MaRk SmItH")
    for display in displays:
        result = check_canonical_name(display=display)
        assert result == {
            "kind": "canonical_name",
            "readable": True,
            "stored": False,
            "name_is_proof": False,
            "canonical_name_display": display,
            "canonical_name_key": "mark smith",
        }


def test_alice_mercer_and_john_carter():
    for display in ("Alice Mercer", "John Carter"):
        result = check_canonical_name(
            display=display,
            holds_sol=False,
            writes_balance=False,
            routes_sol=False,
        )
        assert result["canonical_name_display"] == display
        assert result["canonical_name_key"] == display.lower()
        assert result["stored"] is False
        assert result["name_is_proof"] is False


@pytest.mark.parametrize(
    "display",
    [
        "Alice",
        "Alice Beth Mercer",
        "Alice-Mercer",
        "Alice  Mercer",
        "Alice2 Mercer",
        "A1ice Mercer",
        "Alice_Mercer",
        "Émile Durand",
        "",
        " Alice Mercer",
        "Alice Mercer ",
        None,
        12,
    ],
)
def test_bad_shape(display):
    with pytest.raises(ObservationError) as caught:
        check_canonical_name(display=display)
    assert caught.value.code == "bad_shape"


def test_holds_sol_refused():
    with pytest.raises(ObservationError) as caught:
        check_canonical_name(display="Alice Mercer", holds_sol=True)
    assert caught.value.code == "holds_sol"


def test_writes_balance_refused():
    with pytest.raises(ObservationError) as caught:
        check_canonical_name(display="Alice Mercer", writes_balance=True)
    assert caught.value.code == "writes_balance"


def test_routes_sol_refused():
    with pytest.raises(ObservationError) as caught:
        check_canonical_name(display="Alice Mercer", routes_sol=True)
    assert caught.value.code == "routes_sol"


@pytest.mark.parametrize("flag", ["holds_sol", "writes_balance", "routes_sol"])
def test_non_bool_claim(flag):
    with pytest.raises(ObservationError) as caught:
        check_canonical_name(display="Alice Mercer", **{flag: "yes"})
    assert caught.value.code == "dishonest_claim"


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_canonical_name("Alice Mercer")
