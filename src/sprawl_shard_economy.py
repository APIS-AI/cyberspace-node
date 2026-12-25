class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _require_shard(shard_id):
    if not isinstance(shard_id, str) or shard_id == "":
        raise ObservationError("bad_shard")


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _require_same_state(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if not value:
        raise ObservationError("state_changed")


def check_shard_economy(
    *,
    shard_id,
    enforced=False,
    pays_efficiency=False,
    locks_out=False,
    same_game_state=True,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _require_shard(shard_id)
    _refuse_flag(enforced, "protocol_enforced")
    _refuse_flag(pays_efficiency, "pays_creator")
    _refuse_flag(locks_out, "locked_out")
    _require_same_state(same_game_state)
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "shard_economy",
        "readable": True,
        "stored": False,
        "emergent": True,
        "pays": False,
        "shard_id": shard_id,
    }
