"""Observe whether a reconnect invalidates one ghost membership.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Ghost Replacement:
reconnect by the same identity_id in the same room must invalidate the ghost
membership, and only one active membership per identity_id per room is allowed.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Presence and
Liveness, reconnect sentence: reconnect by a valid identity may replace a
stale ghost membership. The same section says the runtime should not require
all transports to use the same heartbeat source.

Reconnect by the same identity in the same room invalidates the ghost
membership. Only one active membership per identity per room. The runtime
does not require every transport to use the same heartbeat source.

Observation only. This function does not replace a membership, does not store
anything, opens no file, socket, database, or clock, calls no Solana, and
returns no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a runtime ghost observation. code is the refusal id."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _exact_bool(claim: object) -> None:
    if claim is not True and claim is not False:
        raise ObservationError("dishonest_claim")


def check_runtime_ghost(
    *,
    same_identity: bool,
    same_room: bool,
    active_memberships: int,
    shared_heartbeat_required: bool,
) -> dict:
    """Observe a ghost membership without replacing it.

    protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Ghost
    Replacement: reconnect by the same identity_id in the same room must
    invalidate the ghost membership. Only one active membership per
    identity_id per room.

    Presence and Liveness reconnect sentence in that spec: reconnect by a
    valid identity may replace a stale ghost membership. The runtime should
    not require all transports to use the same heartbeat source.

    Reconnect by the same identity in the same room invalidates the ghost
    membership. Only one active membership per identity per room. The runtime
    does not require every transport to use the same heartbeat source.

    This function does not replace a membership, does not store anything,
    opens no file, socket, database, or clock, calls no Solana, and returns
    no balance.
    """
    _exact_bool(same_identity)
    _exact_bool(same_room)
    _exact_bool(shared_heartbeat_required)
    if type(active_memberships) is not int:
        raise ObservationError("bad_count")
    if shared_heartbeat_required is True:
        raise ObservationError("heartbeat_not_required")
    if active_memberships != 1:
        raise ObservationError("membership_not_unique")
    invalidated = same_identity is True and same_room is True
    return {"accepted": True, "invalidated": invalidated, "active": 1}
