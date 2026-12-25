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


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_movement_cap(
    *,
    actor_id,
    subject,
    cap_mps,
    override=False,
    explicit_rule=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(actor_id, "bad_actor")
    if subject not in ("human", "agent"):
        raise ObservationError("bad_subject")
    if isinstance(cap_mps, bool):
        raise ObservationError("dishonest_claim")
    if not isinstance(cap_mps, (int, float)) or not cap_mps > 0:
        raise ObservationError("uncapped")
    _require_bool(override)
    _require_bool(explicit_rule)
    if override and not explicit_rule:
        raise ObservationError("silent_override")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "movement_cap",
        "readable": True,
        "stored": False,
        "capped": True,
        "subject": subject,
        "actor_id": actor_id,
        "cap_mps": cap_mps,
    }
