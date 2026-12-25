class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_alh_signature(
    *,
    bundle_id,
    signed=True,
    manifest_signature=True,
    hashes_match=True,
    creator_key_active=True,
    universally_trusted=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(bundle_id, str) or bundle_id == "":
        raise ObservationError("bad_bundle")
    for flag in (
        signed,
        manifest_signature,
        hashes_match,
        creator_key_active,
        universally_trusted,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        if not isinstance(flag, bool):
            raise ObservationError("dishonest_claim")
    if signed is False:
        raise ObservationError("unsigned")
    if manifest_signature is False:
        raise ObservationError("bad_signature")
    if hashes_match is False:
        raise ObservationError("hash_mismatch")
    if creator_key_active is False:
        raise ObservationError("creator_inactive")
    if universally_trusted is True:
        raise ObservationError("universal_trust")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "alh_signature",
        "readable": True,
        "stored": False,
        "signed": True,
        "universal_trust": False,
        "bundle_id": bundle_id,
    }
