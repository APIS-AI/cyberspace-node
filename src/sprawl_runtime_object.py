"""Observe runtime object and position claims.

protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Objects and Positions:
objects are opaque state carriers. The runtime may store object state and does
not interpret its meaning. Participant and object positions are generic
coordinates only. Movement semantics, physics, and rendering are outside the
core runtime.

check_runtime_object does not store an object or a position, opens no file,
socket, database, or clock, calls no Solana, and returns no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Claim outside section 3 Objects and Positions of the runtime spec."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_runtime_object(
    *,
    subject: str,
    interprets_state: bool,
    applies_physics: bool,
    renders: bool,
) -> dict:
    """Reject a claim that interprets state, applies physics, or renders.

    protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Objects and Positions:
    objects are opaque state carriers. The runtime may store object state and does
    not interpret its meaning. Participant and object positions are generic
    coordinates only. Movement semantics, physics, and rendering are outside the
    core runtime.

    This function does not store an object or a position, opens no file, socket,
    database, or clock, calls no Solana, and returns no balance.
    """
    if not isinstance(subject, str) or subject == "":
        raise ObservationError("subject_missing")
    if interprets_state is not True and interprets_state is not False:
        raise ObservationError("dishonest_claim")
    if applies_physics is not True and applies_physics is not False:
        raise ObservationError("dishonest_claim")
    if renders is not True and renders is not False:
        raise ObservationError("dishonest_claim")
    if subject not in {"object", "position"}:
        raise ObservationError("subject_unknown")
    if interprets_state:
        raise ObservationError("state_opaque")
    if applies_physics:
        raise ObservationError("physics_outside")
    if renders:
        raise ObservationError("rendering_outside")
    return {"accepted": True, "subject": subject, "interpreted": False}
