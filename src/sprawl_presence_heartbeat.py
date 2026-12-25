class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_OWNERS = frozenset(("agent", "cli", "human"))


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_presence_heartbeat(
    *,
    liveness_owner,
    participant_controls,
    universal_heartbeat=False,
    raw_timing=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if liveness_owner not in _OWNERS:
        raise ObservationError("bad_owner")
    if participant_controls != "visibility":
        raise ObservationError("raw_timing")
    _refuse_flag(universal_heartbeat, "universal_heartbeat")
    _refuse_flag(raw_timing, "raw_timing")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "presence_heartbeat",
        "readable": True,
        "stored": False,
        "universal": False,
        "owner": liveness_owner,
    }
