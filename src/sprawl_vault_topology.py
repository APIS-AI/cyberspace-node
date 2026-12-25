class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _require_bool(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def _require_distinct(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if not value:
        raise ObservationError("collapsed_roles")


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_vault_topology(
    *,
    deployment_id,
    same_process=False,
    roles_distinct=True,
    world_redefines_authority=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(deployment_id, "bad_deployment")
    _require_distinct(roles_distinct)
    _require_bool(same_process)
    _refuse_flag(world_redefines_authority, "redefines_authority")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "vault_topology",
        "readable": True,
        "stored": False,
        "distinct": True,
        "same_process": same_process,
        "deployment_id": deployment_id,
    }
