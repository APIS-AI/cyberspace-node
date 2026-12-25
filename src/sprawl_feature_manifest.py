class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _channels(value):
    if not isinstance(value, tuple):
        raise ObservationError("bad_channels")
    for item in value:
        if not isinstance(item, str) or item == "":
            raise ObservationError("bad_channels")


def _refuse_when_true(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _refuse_when_false(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if not value:
        raise ObservationError(code)


def check_feature_manifest(
    *,
    permitted_channels,
    subscribed_channels,
    auto_install=False,
    subscribe_all=False,
    unauthorized_surface=False,
    explicit=True,
    additive=True,
    revocable=True,
    minimal=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _channels(permitted_channels)
    _channels(subscribed_channels)
    permitted = set(permitted_channels)
    for channel in subscribed_channels:
        if channel not in permitted:
            raise ObservationError("unauthorized_surface")
    _refuse_when_true(auto_install, "auto_install")
    _refuse_when_true(subscribe_all, "subscribe_all")
    _refuse_when_true(unauthorized_surface, "unauthorized_surface")
    _refuse_when_false(explicit, "not_explicit")
    _refuse_when_false(additive, "not_additive")
    _refuse_when_false(revocable, "not_revocable")
    _refuse_when_false(minimal, "not_minimal")
    _refuse_when_true(holds_sol, "holds_sol")
    _refuse_when_true(writes_balance, "writes_balance")
    _refuse_when_true(routes_sol, "routes_sol")
    return {
        "kind": "feature_manifest",
        "readable": True,
        "stored": False,
        "installed": False,
        "delivers": subscribed_channels,
    }
