from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_object_registry import ObservationError, check_object_registry

_ACCEPTED = {
    "kind": "object_registry",
    "readable": True,
    "stored": False,
    "registered": False,
    "federated": False,
    "interpreted": False,
    "envelope_opaque": True,
}


def _call(**overrides):
    fields = {
        "object_id": "object-1",
        "owner_identity_id": "owner-1",
        "kind_label": "prop",
        "state_envelope": "opaque-envelope-secret",
    }
    fields.update(overrides)
    return check_object_registry(**fields)


def test_accepted_position_none_history_none():
    result = _call(position=None, history_pointer=None)
    assert result == _ACCEPTED
    assert "opaque-envelope-secret" not in str(result)


def test_accepted_with_position_and_history_string():
    result = _call(
        position={"x": 1, "y": 2.5, "z": -3},
        history_pointer="history-1",
    )
    assert result == _ACCEPTED
    assert "opaque-envelope-secret" not in str(result)


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("object_id", "", "bad_object"),
        ("object_id", None, "bad_object"),
        ("owner_identity_id", "", "bad_owner"),
        ("owner_identity_id", 3, "bad_owner"),
        ("kind_label", "", "bad_kind"),
        ("kind_label", b"prop", "bad_kind"),
        ("state_envelope", "", "bad_envelope"),
        ("state_envelope", None, "bad_envelope"),
        ("position", [], "bad_position"),
        ("position", {"x": 1, "y": 2}, "bad_position"),
        ("position", {"x": True, "y": 2, "z": 3}, "bad_position"),
        ("position", {"x": "1", "y": 2, "z": 3}, "bad_position"),
        ("history_pointer", "", "bad_history"),
        ("history_pointer", 1, "bad_history"),
        ("interpret", True, "external_interpretation"),
        ("federate", True, "deferred"),
        ("holds_sol", True, "holds_sol"),
        ("writes_balance", True, "writes_balance"),
        ("routes_sol", True, "routes_sol"),
        ("interpret", 1, "dishonest_claim"),
    ],
)
def test_refusal_codes(field, value, code):
    with pytest.raises(ObservationError) as caught:
        _call(**{field: value})
    assert caught.value.code == code


def test_positional_call_raises_type_error():
    with pytest.raises(TypeError):
        check_object_registry("object-1", "owner-1", "prop", "opaque-envelope-secret")
