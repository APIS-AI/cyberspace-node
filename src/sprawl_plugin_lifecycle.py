class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_EVENTS = (
    "plugin.on_disable",
    "plugin.on_permission_revoked",
    "plugin.on_subscription_terminated",
    "plugin.on_sandbox_warning",
)

_WARNING = "plugin.on_sandbox_warning"


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_plugin_lifecycle(
    *,
    event_kind,
    keeps_acting=False,
    resubscribes_without_permission=False,
    runs_unsandboxed=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(event_kind, str) or event_kind not in _EVENTS:
        raise ObservationError("bad_event")
    _refuse_flag(keeps_acting, "still_acting")
    _refuse_flag(resubscribes_without_permission, "resubscribe")
    _refuse_flag(runs_unsandboxed, "unsandboxed")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    warning = event_kind == _WARNING
    return {
        "kind": "plugin_lifecycle",
        "readable": True,
        "stored": False,
        "event_kind": event_kind,
        "acting": False,
        "stopped": not warning,
        "reduced": warning,
    }
