class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_STATES = (
    "accepted_native",
    "accepted_translated",
    "accepted_portable_fallback",
    "accepted_declared_fallback",
    "rejected_revoked",
    "rejected_untrusted",
    "rejected_input_scope",
    "rejected_budget",
    "rejected_backend_invalid",
    "rejected_policy",
)


def check_alh_decision(
    *,
    bundle_id,
    state,
    observable=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(bundle_id, str) or bundle_id == "":
        raise ObservationError("bad_bundle")
    if state not in _STATES:
        raise ObservationError("bad_state")
    if (
        not isinstance(observable, bool)
        or not isinstance(holds_sol, bool)
        or not isinstance(writes_balance, bool)
        or not isinstance(routes_sol, bool)
    ):
        raise ObservationError("dishonest_claim")
    if observable is False:
        raise ObservationError("hidden_decision")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    return {
        "kind": "alh_decision",
        "readable": True,
        "stored": False,
        "state": state,
        "bundle_id": bundle_id,
    }
