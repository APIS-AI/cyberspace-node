class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_HOME = "SPRAWL_CLIENT_HOME"

_RECORD_CLASSES = (
    "local_identity",
    "endpoint",
    "session",
    "subscription",
    "inbox",
    "plugin_metadata",
)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_client_storage(
    *,
    home,
    record_class,
    protocol_authority=False,
    registry_internals=False,
    room_authority=False,
    includes_private_key=False,
    unbounded=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(home, str) or home != _HOME:
        raise ObservationError("bad_home")
    if not isinstance(record_class, str) or record_class not in _RECORD_CLASSES:
        raise ObservationError("bad_class")
    _refuse_flag(protocol_authority, "protocol_authority")
    _refuse_flag(registry_internals, "registry_internals")
    _refuse_flag(room_authority, "room_authority")
    _refuse_flag(includes_private_key, "private_key")
    _refuse_flag(unbounded, "unbounded")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "client_storage",
        "readable": True,
        "stored": False,
        "authority": False,
        "separate": True,
    }
