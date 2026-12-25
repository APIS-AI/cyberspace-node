"""Observe skeleton portal operation results.

Spec: protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
sections 9.4 (required portal operations) and 9.6 (portal traversal result).

Observation only. This module writes nothing, stores nothing, calls no
Solana, keeps no balance, and does not traverse. A portal fee is not
collected here. Validity of a placed pair lives in another module.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Portal-result observation refused."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_BARE_ACCEPT = frozenset({"inspect_room_portals", "update_access", "reject_invalid"})


def check_skeleton_portal_result(
    *,
    operation: str,
    destination_room: str | None = None,
    destination_anchor: str | None = None,
    source_portal: str | None = None,
    destination_portal: str | None = None,
    rule_applied: bool | None = None,
    both_ends_placed: bool = False,
    fee: str | None = None,
) -> dict:
    """Record the observed result of one skeleton portal operation.

    Cites protocol/specs/SPRAWL_WORLD_SKELETON_SUBSTRATE_SPEC_V1.md
    sections 9.4 and 9.6. Keyword-only. Writes nothing, stores nothing,
    calls no Solana, keeps no balance, and does not traverse. A portal fee
    is not collected here. A fee, lamports, or balance value in ``fee``
    raises economy_refused before any other check. ``rule_applied`` records
    whether cooldown or capacity rules were applied and does not charge
    anything. Traverse does not require ``both_ends_placed``.
    """
    if fee is not None:
        raise ObservationError("economy_refused")

    if operation == "create_pair":
        return {"accepted": True, "operation": operation, "usable": False}

    if operation == "place_end":
        return {
            "accepted": True,
            "operation": operation,
            "usable": both_ends_placed is True,
        }

    if operation in _BARE_ACCEPT:
        return {"accepted": True, "operation": operation}

    if operation == "traverse":
        answers = (
            destination_room,
            destination_anchor,
            source_portal,
            destination_portal,
        )
        for value in answers:
            if not isinstance(value, str) or value == "":
                raise ObservationError("answer_missing")
        if rule_applied is not True and rule_applied is not False:
            raise ObservationError("answer_missing")
        return {
            "accepted": True,
            "operation": operation,
            "destination_room": destination_room,
            "destination_anchor": destination_anchor,
            "source_portal": source_portal,
            "destination_portal": destination_portal,
            "rule_applied": rule_applied,
        }

    raise ObservationError("op_unknown")
