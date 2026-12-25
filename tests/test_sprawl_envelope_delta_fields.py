"""Envelope delta fields are observed. They are not applied or stored."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_envelope_delta_fields import ObservationError, check_envelope_delta_fields


def _accepted(**extra: object) -> dict[str, object]:
    result: dict[str, object] = {
        "kind": "envelope_delta_fields",
        "readable": True,
        "stored": False,
        "applied": False,
        "holds_sol": False,
        "writes_balance": False,
        "routes_sol": False,
    }
    result.update(extra)
    return result


def test_all_fields_absent() -> None:
    assert check_envelope_delta_fields() == _accepted()
    assert "authoritative" not in check_envelope_delta_fields()
    assert "ordered" not in check_envelope_delta_fields()


def test_fields_present_and_authoritative() -> None:
    result = check_envelope_delta_fields(
        sequence_id="delta-4",
        prior_sequence_id=3,
        base_state_ref="parcel:base",
        authoritative=True,
        confidence=1,
        stale_after=30.0,
        fault_after="t+5",
        ghost=False,
        out_of_order=False,
        applied_blind=False,
        names_renderer=False,
        names_media=False,
    )
    assert result == _accepted(authoritative=True)
    again = check_envelope_delta_fields(
        sequence_id=4,
        prior_sequence_id="delta-3",
        base_state_ref="ref",
        authoritative=False,
        confidence=0.0,
        stale_after="soon",
        fault_after=9,
    )
    assert again == _accepted(authoritative=False)
    assert check_envelope_delta_fields(confidence=0, ghost=True) == _accepted()


def test_ghost_as_truth() -> None:
    with pytest.raises(ObservationError) as caught:
        check_envelope_delta_fields(authoritative=True, ghost=True)
    assert caught.value.code == "ghost_as_truth"


def test_blind_order() -> None:
    with pytest.raises(ObservationError) as caught:
        check_envelope_delta_fields(out_of_order=True, applied_blind=True)
    assert caught.value.code == "blind_order"


def test_out_of_order_not_applied() -> None:
    result = check_envelope_delta_fields(
        sequence_id=3,
        prior_sequence_id=1,
        base_state_ref="base",
        out_of_order=True,
        applied_blind=False,
        authoritative=False,
    )
    assert result == _accepted(authoritative=False, ordered=False)
    assert result["applied"] is False
    assert result["stored"] is False


@pytest.mark.parametrize("value", [-0.01, 1.01, 2, -1, 1.5])
def test_bad_confidence(value: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_envelope_delta_fields(confidence=value)
    assert caught.value.code == "bad_confidence"


def test_renderer() -> None:
    with pytest.raises(ObservationError) as caught:
        check_envelope_delta_fields(names_renderer=True)
    assert caught.value.code == "renderer"


def test_raw_media() -> None:
    with pytest.raises(ObservationError) as caught:
        check_envelope_delta_fields(names_media=True)
    assert caught.value.code == "raw_media"


@pytest.mark.parametrize(
    ("flag", "code"),
    [
        ("holds_sol", "holds_sol"),
        ("writes_balance", "writes_balance"),
        ("routes_sol", "routes_sol"),
    ],
)
def test_sol_flag(flag: str, code: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_envelope_delta_fields(**{flag: True})
    assert caught.value.code == code


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        check_envelope_delta_fields(1)  # type: ignore[misc]


@pytest.mark.parametrize(
    "overrides",
    [
        {"sequence_id": ""},
        {"sequence_id": 1.5},
        {"sequence_id": True},
        {"sequence_id": False},
        {"prior_sequence_id": ""},
        {"prior_sequence_id": 1.0},
        {"base_state_ref": ""},
        {"base_state_ref": 1},
        {"authoritative": 1},
        {"authoritative": "yes"},
        {"confidence": True},
        {"confidence": "0.5"},
        {"confidence": ""},
        {"stale_after": ""},
        {"stale_after": True},
        {"fault_after": ""},
        {"fault_after": False},
        {"ghost": "yes"},
        {"names_renderer": "unity"},
        {"names_media": "mesh"},
    ],
)
def test_bad_field(overrides: dict[str, object]) -> None:
    with pytest.raises(ObservationError) as caught:
        check_envelope_delta_fields(**overrides)
    assert caught.value.code == "bad_field"
