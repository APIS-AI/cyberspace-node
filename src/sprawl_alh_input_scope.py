"""Keyword-only ALH input-scope observation.

Checks a claimed signal name and explicit scope flags. Does not subscribe,
store, read, or write.
"""

_SIGNALS = (
    "on_collision",
    "proximity_trigger",
    "proximity_tag_match",
    "state_delta_available",
    "telemetry_threshold_crossed",
    "local_time_tick",
)


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_alh_input_scope(
    *,
    bundle_id,
    signal,
    granted=True,
    room_graph=False,
    participant_enum=False,
    raw_identity=False,
    object_query=False,
    room_history=False,
    governor_decides=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(bundle_id, str) or bundle_id == "":
        raise ObservationError("bad_bundle")
    if signal not in _SIGNALS:
        raise ObservationError("bad_signal")

    flags = (
        granted,
        room_graph,
        participant_enum,
        raw_identity,
        object_query,
        room_history,
        governor_decides,
        holds_sol,
        writes_balance,
        routes_sol,
    )
    for flag in flags:
        if type(flag) is not bool:
            raise ObservationError("dishonest_claim")

    if granted is False:
        raise ObservationError("signal_denied")
    if room_graph is True:
        raise ObservationError("room_graph")
    if participant_enum is True:
        raise ObservationError("participant_enum")
    if raw_identity is True:
        raise ObservationError("raw_identity")
    if object_query is True:
        raise ObservationError("object_query")
    if room_history is True:
        raise ObservationError("room_history")
    if governor_decides is False:
        raise ObservationError("bundle_decides")
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")

    return {
        "kind": "alh_input_scope",
        "readable": True,
        "stored": False,
        "explicit": True,
        "signal": signal,
        "bundle_id": bundle_id,
    }
