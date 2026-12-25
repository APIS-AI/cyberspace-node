class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _require_true(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if not value:
        raise ObservationError(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_light_client_role(
    *,
    runs_without_klaw,
    headless,
    coupled_to_platform=False,
    renders_world=False,
    interprets_objects=False,
    enforces_economy=False,
    simulates_physics=False,
    registry_authority=False,
    invents_world_command=False,
    klaw_replaces_client=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _require_true(runs_without_klaw, "requires_klaw")
    _require_true(headless, "requires_gui")
    _refuse_flag(coupled_to_platform, "coupled")
    _refuse_flag(renders_world, "renders_world")
    _refuse_flag(interprets_objects, "interprets_objects")
    _refuse_flag(enforces_economy, "enforces_economy")
    _refuse_flag(simulates_physics, "simulates_physics")
    _refuse_flag(registry_authority, "registry_authority")
    _refuse_flag(invents_world_command, "invented_command")
    _refuse_flag(klaw_replaces_client, "klaw_replaces")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "light_client_role",
        "readable": True,
        "stored": False,
        "standalone": True,
    }
