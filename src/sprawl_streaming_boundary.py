class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _one_integer(value):
    if type(value) is not int or value != 1:
        raise ObservationError("multiplex_required")


def check_streaming_boundary(
    *,
    local_stream,
    cross_node_relay=False,
    embedded_in_protocol=False,
    node_owns_cadence=False,
    multiplex_required=False,
    pipes=1,
    auth_contexts=1,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(local_stream, bool):
        raise ObservationError("dishonest_claim")
    _refuse_flag(cross_node_relay, "cross_node_relay")
    _refuse_flag(embedded_in_protocol, "embedded_stream")
    _refuse_flag(node_owns_cadence, "node_cadence")
    _refuse_flag(multiplex_required, "multiplex_required")
    _one_integer(pipes)
    _one_integer(auth_contexts)
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "streaming_boundary",
        "readable": True,
        "stored": False,
        "relays_cross_node": False,
        "cadence": "runtime",
    }
