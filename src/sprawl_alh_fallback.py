class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_FALLBACK_MODES = ("greybox", "static_skin", "reduced", "noop", "public_safe")
_REASONS = ("no_backend", "revoked", "budget", "verification", "policy", "lower_trust")


def check_alh_fallback(
    *,
    bundle_id,
    fallback_mode,
    reason,
    declared=True,
    improvised=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(bundle_id, str) or bundle_id == "":
        raise ObservationError("bad_bundle")
    if fallback_mode not in _FALLBACK_MODES:
        raise ObservationError("bad_fallback")
    if reason not in _REASONS:
        raise ObservationError("bad_reason")
    for flag in (declared, improvised, holds_sol, writes_balance, routes_sol):
        if not isinstance(flag, bool):
            raise ObservationError("dishonest_claim")
    if declared is False:
        raise ObservationError("undeclared")
    if improvised is True:
        raise ObservationError("improvised")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "alh_fallback",
        "readable": True,
        "stored": False,
        "deterministic": True,
        "fallback_mode": fallback_mode,
        "reason": reason,
        "bundle_id": bundle_id,
    }
