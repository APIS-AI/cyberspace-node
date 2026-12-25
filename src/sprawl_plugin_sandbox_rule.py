class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_plugin_sandbox_rule(
    *,
    plugin_id,
    execution_mode,
    sandbox_ready,
    modifies_core=False,
    reads_sibling=False,
    writes_outside=False,
    side_channel=False,
    runs_unsandboxed=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(plugin_id, "bad_plugin")
    if execution_mode not in ("executable", "manifest_only"):
        raise ObservationError("bad_mode")
    if not isinstance(sandbox_ready, bool):
        raise ObservationError("dishonest_claim")
    _refuse_flag(runs_unsandboxed, "unsandboxed")
    if execution_mode == "executable" and sandbox_ready is False:
        raise ObservationError("unavailable")
    _refuse_flag(modifies_core, "core_code")
    _refuse_flag(reads_sibling, "sibling_storage")
    _refuse_flag(writes_outside, "outside_dir")
    _refuse_flag(side_channel, "side_channel")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "plugin_sandbox_rule",
        "readable": True,
        "stored": False,
        "available": True,
        "sandboxed": execution_mode == "executable",
        "backend": "bubblewrap" if execution_mode == "executable" else "none",
        "plugin_id": plugin_id,
    }
