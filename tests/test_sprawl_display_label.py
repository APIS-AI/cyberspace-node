import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_display_label import (
    ObservationError,
    check_display_label,
)


def _valid(**overrides):
    payload = {
        "canonical_display": "Alice Mercer",
        "display_label": "Alice",
        "presentation_name": "Support Two",
        "avatar_name": "Quartermaster Vex",
    }
    payload.update(overrides)
    return payload


def _expect(code, **overrides):
    with pytest.raises(ObservationError) as caught:
        check_display_label(**_valid(**overrides))
    assert caught.value.code == code


def test_accepted():
    result = check_display_label(**_valid())
    assert result == {
        "kind": "display_label",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": "Alice Mercer",
        "local_only": True,
    }


def test_avatar_name_omitted():
    payload = _valid()
    del payload["avatar_name"]
    result = check_display_label(**payload)
    assert result == {
        "kind": "display_label",
        "readable": True,
        "stored": False,
        "name_is_proof": False,
        "canonical_name_display": "Alice Mercer",
        "local_only": True,
    }


def test_bad_canonical():
    _expect("bad_canonical", canonical_display="Alice")


def test_bad_canonical_not_text():
    _expect("bad_canonical", canonical_display=None)


def test_bad_label():
    _expect("bad_label", display_label="")


def test_bad_presentation_name():
    _expect("bad_label", presentation_name="")


def test_bad_avatar_name():
    _expect("bad_label", avatar_name="")


def test_replaces_canonical():
    _expect("replaces_canonical", replaces_canonical=True)


def test_identity_hidden():
    _expect("identity_hidden", avatar_hides_identity=True)


def test_holds_sol():
    _expect("holds_sol", holds_sol=True)


def test_writes_balance():
    _expect("writes_balance", writes_balance=True)


def test_routes_sol():
    _expect("routes_sol", routes_sol=True)


def test_dishonest_claim():
    _expect("dishonest_claim", holds_sol=1)
    _expect("dishonest_claim", writes_balance="yes")
    _expect("dishonest_claim", routes_sol=None)
    _expect("dishonest_claim", replaces_canonical=1)
    _expect("dishonest_claim", avatar_hides_identity="no")


def test_positional_type_error():
    with pytest.raises(TypeError):
        check_display_label(
            "Alice Mercer",
            "Alice",
            "Support Two",
        )
