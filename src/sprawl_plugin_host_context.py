"""Observe host.get_context for one plugin.

SPRAWL_PLUGIN_HOST_API_V1.md section 7.1. The claim is readable and is
not authority. Executable context needs an operational bubblewrap
sandbox. manifest_only names sandbox backend none. Plugin data stays
under plugins/installed/<plugin_id>/data, and the state file is that
plugin's state.sqlite. A core directory or node.sqlite is refused.
The result carries no session id and no private key.

Observation only. No imports. No I/O. Nothing is stored. No Solana call.
"""


class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_MODES = ("executable", "manifest_only")
_TIERS = ("local_dev", "self_hosted", "distributable")
_SANDBOX_STATUSES = ("operational", "unavailable")


def _nonempty(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_plugin_host_context(
    *,
    plugin_id,
    plugin_version,
    execution_mode,
    trust_tier,
    sandbox_backend,
    sandbox_status,
    data_dir,
    state_db_path,
    leaks_session=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    """Read one host.get_context claim. Keyword-only. Nothing is stored."""
    _nonempty(plugin_id, "bad_plugin")
    _nonempty(plugin_version, "bad_version")
    _nonempty(data_dir, "bad_dir")
    _nonempty(state_db_path, "bad_db")
    if execution_mode not in _MODES:
        raise ObservationError("bad_mode")
    if trust_tier not in _TIERS:
        raise ObservationError("bad_tier")
    if sandbox_status not in _SANDBOX_STATUSES:
        raise ObservationError("bad_sandbox")
    if execution_mode == "executable":
        if sandbox_backend != "bubblewrap" or sandbox_status != "operational":
            raise ObservationError("unavailable")
    elif sandbox_backend != "none":
        raise ObservationError("unavailable")
    if "/core/" in data_dir:
        raise ObservationError("core_dir")
    if (
        "plugins/installed/" not in data_dir
        or plugin_id not in data_dir
        or "/data" not in data_dir
    ):
        raise ObservationError("bad_dir")
    if "node.sqlite" in state_db_path:
        raise ObservationError("core_db")
    if plugin_id not in state_db_path or not state_db_path.endswith("state.sqlite"):
        raise ObservationError("bad_db")
    _refuse_flag(leaks_session, "session_leak")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "plugin_host_context",
        "readable": True,
        "stored": False,
        "authority": False,
        "plugin_id": plugin_id,
        "execution_mode": execution_mode,
        "trust_tier": trust_tier,
    }
