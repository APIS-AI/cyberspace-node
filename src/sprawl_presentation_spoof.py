"""Observe canonical presentation spoofing.

Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
section 4.

An operator must not show a canonical badge that was never granted,
an APIS-official badge on a non-official identity, or a local decoration
as a canonical honor, office, or trust marker.

This module only observes that rule. It writes nothing, stores nothing,
opens no file, socket, database, or clock, calls no Solana, and returns
no balance.
"""

from __future__ import annotations


class ObservationError(Exception):
    """A presentation claim failed section 4 observation."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def check_presentation_spoof(
    *,
    shows_ungranted: bool,
    shows_apis_on_nonofficial: bool,
    local_as_canonical_honor: bool,
) -> dict:
    """Observe section 4 of the node operator terms.

    Cites protocol/specs/SPRAWL_NODE_OPERATOR_TERMS_OF_SERVICE_V1.md
    section 4. An operator must not show a canonical badge that was never
    granted, an APIS-official badge on a non-official identity, or a local
    decoration as a canonical honor, office, or trust marker.

    Keyword-only. Values that are not exactly True or False are checked in
    signature order and refused as dishonest_claim. A True flag is refused
    as ungranted_badge, unofficial_apis, or honor_spoof, in that order.
    Otherwise returns {"accepted": True}.
    """
    if shows_ungranted is not True and shows_ungranted is not False:
        raise ObservationError("dishonest_claim")
    if shows_apis_on_nonofficial is not True and shows_apis_on_nonofficial is not False:
        raise ObservationError("dishonest_claim")
    if local_as_canonical_honor is not True and local_as_canonical_honor is not False:
        raise ObservationError("dishonest_claim")
    if shows_ungranted is True:
        raise ObservationError("ungranted_badge")
    if shows_apis_on_nonofficial is True:
        raise ObservationError("unofficial_apis")
    if local_as_canonical_honor is True:
        raise ObservationError("honor_spoof")
    return {"accepted": True}
