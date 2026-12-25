class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _require_member(value, allowed, code):
    if value not in allowed:
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_vault_failure(
    *,
    home_id,
    failure,
    recovery="export",
    destroys_canonical=False,
    steals_ownership=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(home_id, "bad_home")
    _require_member(failure, ("world", "vault", "abuse"), "bad_failure")
    _require_member(recovery, ("export", "replication", "partner"), "bad_recovery")
    _refuse_flag(destroys_canonical, "destroys_inventory")
    _refuse_flag(steals_ownership, "steals_ownership")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "vault_failure",
        "readable": True,
        "stored": False,
        "ownership_intact": True,
        "failure": failure,
        "recovery": recovery,
        "home_id": home_id,
    }
