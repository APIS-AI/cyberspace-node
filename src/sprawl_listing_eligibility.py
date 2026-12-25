"""Observe whether a node may be publicly listed.

Public listing is gated by the validated entry target, not by an internal
node claim. This check does not list a node, open a socket, perform a
handshake, settle a rent hold, or call Solana.
"""


class ObservationError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _nonempty_text(value):
    return isinstance(value, str) and value != ""


def _real_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_listing_eligibility(
    *,
    node_id,
    target_kind,
    target_id,
    x,
    y,
    z,
    public,
    accepts_directory_arrivals,
    target_exists,
    place_exists,
    inside_traversable,
    allows_external_arrivals,
    handshake_ok,
    cache_ttl_seconds=None,
    trusts_internal_claim=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not _nonempty_text(node_id):
        raise ObservationError("bad_node")
    if not _nonempty_text(target_id) or target_kind not in ("parcel", "room"):
        raise ObservationError("bad_target")
    if not (_real_number(x) and _real_number(y) and _real_number(z)):
        raise ObservationError("bad_position")
    for claim in (
        public,
        accepts_directory_arrivals,
        target_exists,
        place_exists,
        inside_traversable,
        allows_external_arrivals,
        handshake_ok,
        trusts_internal_claim,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        if type(claim) is not bool:
            raise ObservationError("dishonest_claim")
    if trusts_internal_claim:
        raise ObservationError("internal_claim")
    if cache_ttl_seconds is not None and (
        isinstance(cache_ttl_seconds, bool)
        or not isinstance(cache_ttl_seconds, int)
        or cache_ttl_seconds < 0
    ):
        raise ObservationError("bad_ttl")
    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")
    listed = (
        target_exists
        and place_exists
        and inside_traversable
        and public
        and allows_external_arrivals
        and handshake_ok
        and accepts_directory_arrivals
    )
    return {
        "kind": "listing_eligibility",
        "readable": True,
        "stored": False,
        "registered": True,
        "settles_hold": False,
        "listed": listed,
        "teleport_closed": not listed,
    }
