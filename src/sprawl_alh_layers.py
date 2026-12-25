"""Keyword-only ALH layer observation. Does not execute a backend."""


class ObservationError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def check_alh_layers(
    *,
    bundle_id,
    has_manifest=True,
    has_portable_logic=True,
    has_backend=True,
    reject_one_backend=False,
    reject_family=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(bundle_id, str) or bundle_id == "":
        raise ObservationError("bad_bundle")
    for flag in (
        has_manifest,
        has_portable_logic,
        has_backend,
        reject_one_backend,
        reject_family,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        if not isinstance(flag, bool):
            raise ObservationError("dishonest_claim")
    if (not has_manifest) or (not has_portable_logic) or (not has_backend):
        raise ObservationError("missing_layer")
    if reject_family:
        raise ObservationError("family_rejected")
    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")
    # reject_one_backend is accepted and does not reject the family.
    family_kept = True
    if reject_one_backend:
        family_kept = True
    return {
        "kind": "alh_layers",
        "readable": True,
        "stored": False,
        "layers": 3,
        "family_kept": family_kept,
        "bundle_id": bundle_id,
    }
