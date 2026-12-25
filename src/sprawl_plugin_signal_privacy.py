class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_PRIVACY = ("structural", "identity_visible", "high_privilege")


def _ascii_token(value):
    if value == "":
        return False
    for ch in value:
        if not ("0" <= ch <= "9" or "A" <= ch <= "Z" or "a" <= ch <= "z" or ch == "_"):
            return False
    return True


def _event_token(value):
    if value == "":
        return False
    for ch in value:
        if not ("A" <= ch <= "Z" or "a" <= ch <= "z" or ch == "_"):
            return False
    return True


def _signal_ok(signal):
    if not isinstance(signal, str):
        return False
    domain, dot, rest = signal.partition(".")
    if dot != "." or "." in rest or not rest.startswith("on_"):
        return False
    return _ascii_token(domain) and _event_token(rest[3:])


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_plugin_signal_privacy(
    *,
    signal,
    privacy,
    permission,
    has_permission,
    dumps_private=False,
    relaxes_baseline=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not _signal_ok(signal):
        raise ObservationError("bad_signal")
    if not isinstance(privacy, str) or privacy not in _PRIVACY:
        raise ObservationError("bad_privacy")
    if not isinstance(permission, str) or permission == "":
        raise ObservationError("bad_permission")
    if not isinstance(has_permission, bool):
        raise ObservationError("dishonest_claim")
    if not has_permission:
        raise ObservationError("permission_denied")
    _refuse_flag(relaxes_baseline, "relaxed")
    _refuse_flag(dumps_private, "private_dump")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "plugin_signal_privacy",
        "readable": True,
        "stored": False,
        "classification": privacy,
        "delivered": True,
        "body_stored": False,
    }
