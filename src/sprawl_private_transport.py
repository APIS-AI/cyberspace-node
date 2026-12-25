class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_PUBLIC_TRAFFIC = (
    "public_chat",
    "presence",
    "movement",
    "membership",
    "public_object",
)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_private_transport(
    *,
    traffic,
    kernel_dm=False,
    hold_mail=False,
    frozen_surface=False,
    picked_format=False,
    plaintext_wrap=False,
    mark_consumed=False,
    plugin_starts_process=False,
    core_dm_tool=False,
    default_dm_sub=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if traffic not in _PUBLIC_TRAFFIC:
        raise ObservationError("kernel_dm")
    _refuse_flag(kernel_dm, "kernel_dm")
    _refuse_flag(hold_mail, "hold_mail")
    _refuse_flag(frozen_surface, "frozen_surface")
    _refuse_flag(picked_format, "picked_format")
    _refuse_flag(plaintext_wrap, "plaintext_wrap")
    _refuse_flag(mark_consumed, "mark_consumed_unscoped")
    _refuse_flag(plugin_starts_process, "plugin_starts_process")
    _refuse_flag(core_dm_tool, "core_dm_tool")
    _refuse_flag(default_dm_sub, "default_dm_sub")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "private_transport",
        "readable": True,
        "stored": False,
        "carries_private": False,
        "traffic": traffic,
    }
