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


def check_inventory_home(
    *,
    subject_id,
    home_id,
    world_default=False,
    collapses_roles=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(subject_id, "bad_subject")
    _nonempty_text(home_id, "bad_home")
    _refuse_flag(world_default, "world_default")
    _refuse_flag(collapses_roles, "collapsed_roles")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "inventory_home",
        "readable": True,
        "stored": False,
        "canonical": True,
        "durable": True,
        "subject_id": subject_id,
        "home_id": home_id,
    }
