"""Observation of skeleton movement operations.

Cites protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md section 7.2.
This module writes nothing, stores nothing, calls no Solana, keeps no balance,
and does not move the participant.
"""

from __future__ import annotations


class ObservationError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_FORM_FREE = frozenset({"inspect_state", "resolve_room", "reject_invalid"})
_MOVE_FORMS = frozenset({"delta", "absolute"})
_PORTAL_FORM = "portal"


def check_skeleton_move_ops(*, operation: str, form: str | None = None) -> dict:
    """Observe a section 7.2 movement operation without applying it.

    Spec: protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md section 7.2.

    Minimum operations are inspect current position/state (inspect_state),
    submit move intent (move_intent), submit portal traversal intent
    (portal_intent), resolve current room from absolute position
    (resolve_room), and reject invalid move (reject_invalid).

    A move intent may be delta movement (dx, dy, dz) or an absolute target
    position. Both are stable forms. At least one stable move-intent form
    must exist. This function accepts either.

    portal_intent is not an ordinary move. It is accepted only when form is
    portal. A delta or absolute form on portal_intent is form_mismatch. A
    portal form on move_intent is form_mismatch.

    inspect_state, resolve_room, and reject_invalid accept with form ignored.

    Writes nothing. Stores nothing. Calls no Solana. Keeps no balance.
    Does not move the participant.
    """
    if operation == "":
        raise ObservationError("op_missing")
    if operation in _FORM_FREE:
        return {"accepted": True, "operation": operation}
    if operation == "move_intent":
        if form is None:
            raise ObservationError("form_missing")
        if form == _PORTAL_FORM:
            raise ObservationError("form_mismatch")
        if form in _MOVE_FORMS:
            return {"accepted": True, "operation": operation}
        raise ObservationError("form_unknown")
    if operation == "portal_intent":
        if form is None:
            raise ObservationError("form_missing")
        if form in _MOVE_FORMS:
            raise ObservationError("form_mismatch")
        if form == _PORTAL_FORM:
            return {"accepted": True, "operation": operation}
        raise ObservationError("form_unknown")
    raise ObservationError("op_unknown")
