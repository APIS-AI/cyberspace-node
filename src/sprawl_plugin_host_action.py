class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_ACTIONS = (
    "room.allow_join",
    "room.deny_join",
)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_plugin_host_action(
    *,
    action_id,
    target_room_id,
    assumes_final=False,
    hidden_call=False,
    bypasses_permission=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(action_id, str) or action_id not in _ACTIONS:
        raise ObservationError("not_cataloged")
    _nonempty_text(target_room_id, "bad_target")
    _refuse_flag(assumes_final, "not_final")
    _refuse_flag(hidden_call, "hidden_call")
    _refuse_flag(bypasses_permission, "permission_bypass")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "plugin_host_action",
        "readable": True,
        "stored": False,
        "executed": False,
        "final": False,
        "action_id": action_id,
        "target_room_id": target_room_id,
    }
