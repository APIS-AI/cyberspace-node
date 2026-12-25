class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_alh_privacy(
    *,
    bundle_id,
    scoped_input=True,
    signals_auditable=True,
    identity_signal=False,
    identity_approved=False,
    signed=True,
    identity_recorded=True,
    fallback_present=True,
    bypass_node=False,
    bypass_relay=False,
    bypass_retention=False,
    bypass_client=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(bundle_id, str) or bundle_id == "":
        raise ObservationError("bad_bundle")

    flags = (
        scoped_input,
        signals_auditable,
        identity_signal,
        identity_approved,
        signed,
        identity_recorded,
        fallback_present,
        bypass_node,
        bypass_relay,
        bypass_retention,
        bypass_client,
        holds_sol,
        writes_balance,
        routes_sol,
    )
    for flag in flags:
        if not isinstance(flag, bool):
            raise ObservationError("dishonest_claim")

    if scoped_input is False:
        raise ObservationError("unscoped")
    if signals_auditable is False:
        raise ObservationError("hidden_signals")
    if identity_signal is True and identity_approved is False:
        raise ObservationError("identity_signal")
    if signed is False:
        raise ObservationError("unsigned")
    if identity_recorded is False:
        raise ObservationError("unrecorded")
    if fallback_present is False:
        raise ObservationError("no_fallback")
    if bypass_node is True:
        raise ObservationError("bypass_node")
    if bypass_relay is True:
        raise ObservationError("bypass_relay")
    if bypass_retention is True:
        raise ObservationError("bypass_retention")
    if bypass_client is True:
        raise ObservationError("bypass_client")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "alh_privacy",
        "readable": True,
        "stored": False,
        "surveillance": False,
        "bundle_id": bundle_id,
    }
