"""Observe a node public-key lookup claim.

A node may cache a public-key lookup. It must not redefine canonical key
ownership or invent a local canonical binding. This function does not
itself verify. Nothing is stored. No signature is checked, no registry is
queried, and Solana is not called.
"""


class ObservationError(Exception):
    """Local refusal of a node key verification observation."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_node_key_verification(
    *,
    identity_id,
    key_id,
    public_key_bound=True,
    cache_lookup=False,
    redefines_ownership=False,
    local_binding=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Observe one node key claim.

    Keyword-only. Observation only: the result is readable and not stored.
    verified_here stays false. cache_lookup may be false or true only when
    the public key is bound and the claim does not invent ownership.
    """
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    for flag in (holds_sol, writes_balance, routes_sol):
        if flag is not False:
            raise ObservationError("dishonest_claim")

    if type(identity_id) is not str or identity_id == "":
        raise ObservationError("missing_field")
    if type(key_id) is not str or key_id == "":
        raise ObservationError("missing_field")

    if public_key_bound is not True:
        raise ObservationError("unbound")

    if redefines_ownership is True:
        raise ObservationError("redefines_ownership")
    if local_binding is True:
        raise ObservationError("local_binding")

    if type(cache_lookup) is not bool:
        raise ObservationError("bad_cache")

    return {
        "kind": "node_key_verification",
        "readable": True,
        "stored": False,
        "verified_here": False,
        "cache_lookup": cache_lookup,
    }
