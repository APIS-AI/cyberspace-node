"""Observe runtime avatar claims without creating or storing an avatar.

Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Avatars.
An avatar is node-local presentation and control state, not a canonical
registry identity. Humans and agents are not avatars by default. The acting
identity stays accountable and visible. Control does not transfer ownership.
Inventory ownership stays separate. A grant is revocable local control, not
identity reassignment. This module does not create an avatar, does not store
anything, opens no file, socket, database, or clock, calls no Solana, and
returns no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """A runtime avatar claim was refused. The code attribute names the refusal."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACCEPTED = (
    "local_presentation",
    "accountable_identity",
    "control_without_ownership",
    "inventory_separate",
    "grant_revocable",
)

_REFUSALS = {
    "canonical_identity": "not_identity",
    "default_avatar": "not_default",
    "hide_actor": "actor_hidden",
    "control_is_ownership": "ownership_unchanged",
    "grant_reassigns_identity": "not_reassignment",
}


def check_runtime_avatar(*, claim: str) -> dict:
    """Check one runtime avatar claim. Observation only.

    Cites protocol/specs/SPRAWL_NODE_RUNTIME_TECH_SPEC_V1.md section 3 Avatars.
    Does not create an avatar, does not store anything, opens no file, socket,
    database, or clock, calls no Solana, and returns no balance.
    """
    if not isinstance(claim, str) or claim == "":
        raise ObservationError("claim_missing")
    refusal = _REFUSALS.get(claim)
    if refusal is not None:
        raise ObservationError(refusal)
    if claim in _ACCEPTED:
        return {"accepted": True, "claim": claim}
    raise ObservationError("claim_unknown")
