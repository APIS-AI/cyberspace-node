"""Observe APIS staff entry under node operator terms.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
section 5. The operative listing rule is
identity/specs/SPRAWL_CANONICAL_LISTING_AND_LEGAL_AUTHORITY_V1.md.
This module only observes that section.

A staff credential is not entry. Without a live grant, staff are any
other identity and a refuse, kick, or ban does not delist. With a live
grant, admit keeps the listing, and kick, ban, or refuse is a removal
the identity server records. The node cannot restore that listing. A
foreign network is not bound. The open node does not implement the grant.
"""

from __future__ import annotations


class ObservationError(Exception):
    """Refusal from a staff-entry observation. ``code`` is the reason."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_ACTIONS = frozenset(("admit", "kick", "ban", "refuse"))


def check_staff_entry(
    *,
    credential_only: bool,
    live_grant: bool,
    action: str,
    foreign_network: bool,
) -> dict:
    """Observe one staff-entry claim.

    Keyword-only. Writes nothing, stores nothing, opens no file, socket,
    database, or clock, calls no Solana, and returns no balance. It does
    not record a listing withdrawal and the node cannot restore one.
    """
    if type(action) is not str or action == "":
        raise ObservationError("action_missing")
    if credential_only is not True and credential_only is not False:
        raise ObservationError("dishonest_claim")
    if live_grant is not True and live_grant is not False:
        raise ObservationError("dishonest_claim")
    if foreign_network is not True and foreign_network is not False:
        raise ObservationError("dishonest_claim")
    if action not in _ACTIONS:
        raise ObservationError("action_unknown")
    if foreign_network is True:
        raise ObservationError("foreign_not_bound")
    if credential_only is True and live_grant is True:
        raise ObservationError("claim_mismatch")
    if action == "admit":
        if live_grant is True:
            return {"accepted": True, "action": "admit", "listing": "kept"}
        raise ObservationError("credential_not_entry")
    if live_grant is False:
        return {"accepted": True, "action": action, "listing": "kept"}
    raise ObservationError("staff_removal")
