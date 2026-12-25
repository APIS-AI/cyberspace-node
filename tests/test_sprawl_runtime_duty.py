"""Tests for node runtime duty observation."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NODE_DIR = Path(__file__).resolve().parents[1]
if str(NODE_DIR / "src") not in sys.path:
    sys.path.insert(0, str(NODE_DIR / "src"))

from sprawl_runtime_duty import ObservationError, check_runtime_duty


_ACCEPTED = (
    "session_login",
    "room_lifecycle",
    "participant_membership",
    "message_routing",
    "object_registration",
    "position_tracking",
    "artifact_registration",
    "artifact_lock",
    "room_archival",
)

_NOT_RESPONSIBLE = (
    "rendering",
    "world_rules",
    "prompt_logic",
    "client_ux",
    "internal_balance",
    "stream_federation",
)

_RETIRED = (
    "commerce_account",
    "commerce_credit",
    "commerce_transfer",
    "commerce_escrow",
)


@pytest.mark.parametrize("duty", _ACCEPTED)
def test_accepted_duties(duty: str) -> None:
    assert check_runtime_duty(duty=duty) == {"accepted": True, "duty": duty}


@pytest.mark.parametrize("duty", _NOT_RESPONSIBLE)
def test_not_responsible_duties(duty: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_runtime_duty(duty=duty)
    assert caught.value.code == "not_responsible"


@pytest.mark.parametrize("duty", _RETIRED)
def test_retired_ledger_duties(duty: str) -> None:
    with pytest.raises(ObservationError) as caught:
        check_runtime_duty(duty=duty)
    assert caught.value.code == "retired_ledger"


def test_duty_unknown_relay() -> None:
    with pytest.raises(ObservationError) as caught:
        check_runtime_duty(duty="relay")
    assert caught.value.code == "duty_unknown"


@pytest.mark.parametrize("duty", ("", None))
def test_duty_missing(duty: object) -> None:
    with pytest.raises(ObservationError) as caught:
        check_runtime_duty(duty=duty)  # type: ignore[arg-type]
    assert caught.value.code == "duty_missing"


def test_positional_duty_is_type_error() -> None:
    with pytest.raises(TypeError):
        check_runtime_duty("session_login")  # type: ignore[misc]
