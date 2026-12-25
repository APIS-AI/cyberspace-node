"""Observe whether a named duty belongs to the node runtime.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 1.

The runtime is responsible for session login, room lifecycle, participant
membership, message routing, object registration, position tracking, artifact
registration, artifact locks, and room archival. It is not responsible for
rendering, world-specific rules, prompt logic, client UX, an internal balance,
or cross-node stream federation. The commerce account, credit, transfer, and
escrow duties named near that list are the retired ledger. There is no
internal economy. This function does not store anything, does not
open a file, socket, database, or clock, does not call Solana, and does not
return a balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """A duty name was rejected by runtime-duty observation."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


_ACCEPTED = frozenset(
    {
        "session_login",
        "room_lifecycle",
        "participant_membership",
        "message_routing",
        "object_registration",
        "position_tracking",
        "artifact_registration",
        "artifact_lock",
        "room_archival",
    }
)

_NOT_RESPONSIBLE = frozenset(
    {
        "rendering",
        "world_rules",
        "prompt_logic",
        "client_ux",
        "internal_balance",
        "stream_federation",
    }
)

_RETIRED_LEDGER = frozenset(
    {
        "commerce_account",
        "commerce_credit",
        "commerce_transfer",
        "commerce_escrow",
    }
)


def check_runtime_duty(*, duty: str) -> dict:
    """Classify one named runtime duty.

    protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 1.

    Accepted duties are session login, room lifecycle, participant membership,
    message routing, object registration, position tracking, artifact
    registration, artifact locks, and room archival. Rendering, world-specific
    rules, prompt logic, client UX, an internal balance, and cross-node stream
    federation are outside the runtime. Commerce account, credit, transfer, and
    escrow are the retired ledger. There is no internal economy. This function does not store anything, does not open a file,
    socket, database, or clock, does not call Solana, and does not return a
    balance.
    """
    if not isinstance(duty, str) or duty == "":
        raise ObservationError("duty_missing")
    if duty in _ACCEPTED:
        return {"accepted": True, "duty": duty}
    if duty in _NOT_RESPONSIBLE:
        raise ObservationError("not_responsible")
    if duty in _RETIRED_LEDGER:
        raise ObservationError("retired_ledger")
    raise ObservationError("duty_unknown")
