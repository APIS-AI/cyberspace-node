class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_DELEGATED = ("possession", "custody", "control", "payload_access")


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _require_delegated(value):
    if value not in _DELEGATED:
        raise ObservationError("bad_delegation")


def check_vault_handoff(
    *,
    owner_id,
    vault_id,
    world_id,
    delegated="possession",
    session_ended=False,
    local_state_kept=False,
    ownership_moves=False,
    home_moves=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(owner_id, "bad_owner")
    _nonempty_text(vault_id, "bad_vault")
    _nonempty_text(world_id, "bad_world")
    _require_delegated(delegated)
    _refuse_flag(ownership_moves, "ownership_move")
    _refuse_flag(home_moves, "home_move")
    _require_bool(session_ended)
    _require_bool(local_state_kept)
    if session_ended and local_state_kept:
        raise ObservationError("local_state_kept")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "vault_handoff",
        "readable": True,
        "stored": False,
        "ownership_stays": True,
        "home_stays": True,
        "owner_id": owner_id,
        "vault_id": vault_id,
        "world_id": world_id,
        "delegated": delegated,
    }
