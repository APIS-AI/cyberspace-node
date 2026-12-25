from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_skeleton_acceptance import ObservationError, check_skeleton_acceptance


@pytest.mark.parametrize(
    "case",
    ("inspect_position", "valid_move", "room_card"),
)
def test_accepted_cases_are_compact(case: str) -> None:
    assert check_skeleton_acceptance(case=case) == {"accepted": True, "case": case}


def test_compact_false_is_raw_dump() -> None:
    with pytest.raises(ObservationError) as caught:
        check_skeleton_acceptance(case="inspect_position", compact=False)
    assert caught.value.code == "raw_dump"


def test_refusal_with_reason_uses_case_code() -> None:
    with pytest.raises(ObservationError) as caught:
        check_skeleton_acceptance(case="out_of_bounds", reason="past the shell")
    assert caught.value.code == "out_of_bounds"


def test_reason_missing() -> None:
    with pytest.raises(ObservationError) as caught:
        check_skeleton_acceptance(case="blocked_geometry")
    assert caught.value.code == "reason_missing"


def test_reason_not_distinct() -> None:
    with pytest.raises(ObservationError) as caught:
        check_skeleton_acceptance(
            case="portal_access_denied",
            reason="not permitted",
            distinct=False,
        )
    assert caught.value.code == "reason_not_distinct"


def test_overlap_rejected() -> None:
    with pytest.raises(ObservationError) as caught:
        check_skeleton_acceptance(case="overlap_state")
    assert caught.value.code == "overlap_rejected"


def test_case_unknown() -> None:
    with pytest.raises(ObservationError) as caught:
        check_skeleton_acceptance(case="not_a_real_case")
    assert caught.value.code == "case_unknown"


def test_positional_case_is_type_error() -> None:
    with pytest.raises(TypeError):
        check_skeleton_acceptance("inspect_position")
