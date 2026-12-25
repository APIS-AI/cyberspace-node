"""Observe a runtime login step before room participation.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3
Identity Resolution and Login and Session Activation.

The runtime resolves an active identity before room participation.
Login is challenge/response. A successful login produces a session.
Replay protection is mandatory on activation. The manifest is
permission-filtered. Login alone is not enough to receive room state.

This function does not log anyone in, does not issue a token, does not
store anything, opens no file, socket, database, or clock, calls no
Solana, and returns no balance.
"""

from __future__ import annotations

_STEPS = frozenset({"resolve", "challenge", "activate", "manifest"})


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _exact_bool(value: object) -> bool:
    return value is True or value is False


def check_runtime_login(
    *,
    step: str,
    identity_resolved: bool,
    replay_protected: bool,
    manifest_filtered: bool,
    delivers_room_events: bool,
) -> dict:
    """Read one runtime login step. Keyword-only. Nothing is stored.

    Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3
    Identity Resolution and Login and Session Activation.
    """
    if type(step) is not str or step == "":
        raise ObservationError("step_missing")
    if not _exact_bool(identity_resolved):
        raise ObservationError("dishonest_claim")
    if not _exact_bool(replay_protected):
        raise ObservationError("dishonest_claim")
    if not _exact_bool(manifest_filtered):
        raise ObservationError("dishonest_claim")
    if not _exact_bool(delivers_room_events):
        raise ObservationError("dishonest_claim")
    if step not in _STEPS:
        raise ObservationError("step_unknown")
    if delivers_room_events is True:
        raise ObservationError("login_not_delivery")
    if identity_resolved is False:
        raise ObservationError("identity_unresolved")
    if step == "activate" and replay_protected is False:
        raise ObservationError("replay_open")
    if step == "manifest" and manifest_filtered is False:
        raise ObservationError("unfiltered_manifest")
    return {"accepted": True, "step": step, "stored": False}
