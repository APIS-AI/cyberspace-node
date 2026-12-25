"""Tests for runtime object and position observation.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Objects and Positions:
objects are opaque state carriers. The runtime may store object state and does
not interpret its meaning. Participant and object positions are generic
coordinates only. Movement semantics, physics, and rendering are outside the
core runtime.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_object import ObservationError, check_runtime_object


def test_object_accepted_when_flags_false() -> None:
    result = check_runtime_object(
        subject="object",
        interprets_state=False,
        applies_physics=False,
        renders=False,
    )
    assert result == {"accepted": True, "subject": "object", "interpreted": False}


def test_position_accepted_when_flags_false() -> None:
    result = check_runtime_object(
        subject="position",
        interprets_state=False,
        applies_physics=False,
        renders=False,
    )
    assert result == {"accepted": True, "subject": "position", "interpreted": False}


@pytest.mark.parametrize("subject", ["object", "position"])
def test_interprets_state_true_is_state_opaque(subject: str) -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_object(
            subject=subject,
            interprets_state=True,
            applies_physics=False,
            renders=False,
        )
    assert raised.value.code == "state_opaque"


@pytest.mark.parametrize("subject", ["object", "position"])
def test_applies_physics_true_is_physics_outside(subject: str) -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_object(
            subject=subject,
            interprets_state=False,
            applies_physics=True,
            renders=False,
        )
    assert raised.value.code == "physics_outside"


@pytest.mark.parametrize("subject", ["object", "position"])
def test_renders_true_is_rendering_outside(subject: str) -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_object(
            subject=subject,
            interprets_state=False,
            applies_physics=False,
            renders=True,
        )
    assert raised.value.code == "rendering_outside"


def test_subject_unknown_avatar() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_object(
            subject="avatar",
            interprets_state=False,
            applies_physics=False,
            renders=False,
        )
    assert raised.value.code == "subject_unknown"


@pytest.mark.parametrize("subject", ["", None])
def test_subject_missing(subject: object) -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_object(
            subject=subject,
            interprets_state=False,
            applies_physics=False,
            renders=False,
        )
    assert raised.value.code == "subject_missing"


def test_dishonest_claim_interprets_state_int() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_object(
            subject="object",
            interprets_state=1,
            applies_physics=False,
            renders=False,
        )
    assert raised.value.code == "dishonest_claim"


def test_dishonest_claim_applies_physics_str() -> None:
        with pytest.raises(ObservationError) as raised:
            check_runtime_object(
                subject="object",
                interprets_state=False,
                applies_physics="yes",
                renders=False,
            )
        assert raised.value.code == "dishonest_claim"


def test_dishonest_claim_renders_none() -> None:
    with pytest.raises(ObservationError) as raised:
        check_runtime_object(
            subject="object",
            interprets_state=False,
            applies_physics=False,
            renders=None,
        )
    assert raised.value.code == "dishonest_claim"


def test_positional_arguments_raise_typeerror() -> None:
    with pytest.raises(TypeError):
        check_runtime_object("object", False, False, False)
