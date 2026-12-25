class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_relay_access(
    *,
    mode,
    direct_warned=False,
    protocol_billing=False,
    plugin_relay_required=False,
    universal_pipe=False,
    redesigns_client=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if mode not in ("direct", "relay"):
        raise ObservationError("bad_mode")
    if not isinstance(direct_warned, bool):
        raise ObservationError("dishonest_claim")
    if mode == "direct" and not direct_warned:
        raise ObservationError("direct_unwarned")
    _refuse_flag(protocol_billing, "protocol_billing")
    _refuse_flag(plugin_relay_required, "protocol_requirement")
    _refuse_flag(universal_pipe, "universal_pipe")
    _refuse_flag(redesigns_client, "redesign")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "relay_access",
        "readable": True,
        "stored": False,
        "direct_default": True,
        "mode": mode,
    }
