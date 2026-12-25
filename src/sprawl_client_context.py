class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_LOCAL_FIELDS = (
    "session_id",
    "pty_id",
    "participant_binding",
    "cached_room",
    "plugin_state",
)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _check_local_fields(value):
    if not isinstance(value, tuple) or any(field not in _LOCAL_FIELDS for field in value):
        raise ObservationError("bad_field")


def check_client_context(
    *,
    client_context_ref,
    local_fields,
    leaks_klaw_session=False,
    treats_local_as_canonical=False,
    klaw_is_protocol=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
    includes_private_key=False,
):
    _nonempty_text(client_context_ref, "bad_ref")
    _check_local_fields(local_fields)
    _refuse_flag(leaks_klaw_session, "klaw_session")
    _refuse_flag(treats_local_as_canonical, "canonical_leak")
    _refuse_flag(klaw_is_protocol, "protocol_fork")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    _refuse_flag(includes_private_key, "private_key")
    return {
        "kind": "client_context",
        "readable": True,
        "stored": False,
        "canonical": False,
    }
