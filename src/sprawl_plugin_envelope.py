class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_ENVELOPE_TYPES = ("request", "response", "event")

# correlation is request_id on request and response, and event_id on event.
_CORRELATION_FIELD = {
    "request": "request_id",
    "response": "request_id",
    "event": "event_id",
}


def _require_true(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value is not True:
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_plugin_envelope(
    *,
    envelope_type,
    correlation,
    opaque_body=True,
    predicts_ghost=False,
    dumps_body=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if envelope_type not in _ENVELOPE_TYPES:
        raise ObservationError("bad_type")
    if not isinstance(correlation, str) or correlation == "":
        raise ObservationError("bad_correlation")
    # Checked, then dropped. The body is never accepted or kept.
    _CORRELATION_FIELD[envelope_type]
    _require_true(opaque_body, "body_exposed")
    # V1 does not require predictive ghosting on every host call.
    _refuse_flag(predicts_ghost, "not_required")
    _refuse_flag(dumps_body, "body_dump")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "plugin_envelope",
        "readable": True,
        "stored": False,
        "async_safe": True,
        "ghosting": False,
        "body_stored": False,
        "envelope_type": envelope_type,
    }
