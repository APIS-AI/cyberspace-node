"""Runtime login observation: accepted steps and every refusal.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3
Identity Resolution and Login and Session Activation.

The runtime resolves an active identity before room participation.
Login is challenge/response. A successful login produces a session.
Replay protection is mandatory on activation. The manifest is
permission-filtered. Login alone is not enough to receive room state.
Observation only: this does not log anyone in, issue a token, store
anything, open a file, socket, database, or clock, call Solana, or
return a balance.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sprawl_runtime_login import ObservationError, check_runtime_login


def _ok(**overrides: object) -> dict:
    payload: dict = {
        "step": "resolve",
        "identity_resolved": True,
        "replay_protected": True,
        "manifest_filtered": True,
        "delivers_room_events": False,
    }
    payload.update(overrides)
    return payload


def _code(**overrides: object) -> str:
    with pytest.raises(ObservationError) as raised:
        check_runtime_login(**_ok(**overrides))
    return raised.value.code


def test_accepted_steps() -> None:
    for step in ("resolve", "challenge", "activate", "manifest"):
        result = check_runtime_login(**_ok(step=step))
        assert result == {"accepted": True, "step": step, "stored": False}
        assert "token" not in "".join(result)


def test_resolve_without_replay_or_filter() -> None:
    result = check_runtime_login(
        **_ok(
            step="resolve",
            replay_protected=False,
            manifest_filtered=False,
        )
    )
    assert result == {"accepted": True, "step": "resolve", "stored": False}


def test_login_not_delivery() -> None:
    assert _code(step="resolve", delivers_room_events=True) == "login_not_delivery"


def test_identity_unresolved() -> None:
    assert _code(step="challenge", identity_resolved=False) == "identity_unresolved"


def test_replay_open() -> None:
    assert _code(step="activate", replay_protected=False) == "replay_open"


def test_unfiltered_manifest() -> None:
    assert _code(step="manifest", manifest_filtered=False) == "unfiltered_manifest"


def test_step_unknown() -> None:
    assert _code(step="cache") == "step_unknown"


def test_step_missing() -> None:
    assert _code(step="") == "step_missing"
    assert _code(step=None) == "step_missing"


def test_dishonest_claim() -> None:
    assert _code(identity_resolved=1) == "dishonest_claim"


def test_positional_type_error() -> None:
    with pytest.raises(TypeError):
        check_runtime_login("resolve", True, True, True, False)  # type: ignore[misc]
