"""Observe local speech sovereignty against the canonical grid policy.

Cites protocol/specs/SPRAWL_CANONICAL_SPEECH_AND_GRID_POLICY_V1.md
section 5. A sovereign operator may run a stricter local policy. The
canonical grid does not promise every node is a universal safe space.
Staff entry is an identity-server rule and does not bind a foreign
network. This function does not grant staff entry.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a speech-sovereignty observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACCEPTED = frozenset(
    (
        "stricter",
        "own_client",
        "own_plugins",
        "paid_relay",
    )
)


def check_speech_sovereignty(
    *,
    local_policy: str,
    claims_universal_safe_space: bool,
    foreign_network: bool,
) -> dict:
    """Accept a sovereign local policy under section 5.

    Keyword-only. Writes nothing, stores nothing, opens no file, socket,
    database, or clock, calls no Solana, and returns no balance. Does not
    grant staff entry.
    """
    if type(local_policy) is not str or local_policy == "":
        raise ObservationError("local_policy_missing")
    if (claims_universal_safe_space is not True and claims_universal_safe_space is not False) or (
        foreign_network is not True and foreign_network is not False
    ):
        raise ObservationError("dishonest_claim")
    if foreign_network is True:
        raise ObservationError("foreign_not_bound")
    if claims_universal_safe_space is True:
        raise ObservationError("safe_space_refused")
    if local_policy == "canonical_values_required":
        raise ObservationError("sovereignty_refused")
    if local_policy in _ACCEPTED:
        return {"accepted": True, "local_policy": local_policy}
    raise ObservationError("local_policy_unknown")
