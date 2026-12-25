class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_POLICIES = ("refuse_connect", "connect_read_only", "escalate_to_operator")


def _as_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    return value


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_plugin_install(
    *,
    required,
    signature_ok,
    operator_enables,
    policy,
    auto_install=False,
    silent_execute=False,
    alters_protocol=False,
    headless_auto=False,
    trust_match=False,
    sandboxed=False,
    policy_permits_auto=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    required_flag = _as_bool(required)
    signature_flag = _as_bool(signature_ok)
    operator_flag = _as_bool(operator_enables)
    if not isinstance(policy, str) or policy not in _POLICIES:
        raise ObservationError("bad_policy")
    _refuse_flag(auto_install, "auto_install")
    _refuse_flag(silent_execute, "silent_execute")
    _refuse_flag(alters_protocol, "alters_protocol")
    headless = _as_bool(headless_auto)
    trust = _as_bool(trust_match)
    sandbox = _as_bool(sandboxed)
    permits = _as_bool(policy_permits_auto)
    if headless and not (trust and sandbox and permits):
        raise ObservationError("auto_accept")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "plugin_install",
        "readable": True,
        "stored": False,
        "installed": False,
        "enabled": False,
        "policy": policy,
        "features_blocked": required_flag and not (signature_flag and operator_flag),
    }
