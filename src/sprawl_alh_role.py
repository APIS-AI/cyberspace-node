class ObservationError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def check_alh_role(
    *,
    subject_id,
    world_engine=False,
    marketplace=False,
    hardware_locked=False,
    outside_contract=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if not isinstance(subject_id, str) or subject_id == "":
        raise ObservationError("bad_subject")

    flags = (
        ("world_engine", world_engine),
        ("marketplace", marketplace),
        ("hardware_locked", hardware_locked),
        ("outside_contract", outside_contract),
        ("holds_sol", holds_sol),
        ("writes_balance", writes_balance),
        ("routes_sol", routes_sol),
    )
    for code, flag in flags:
        if not isinstance(flag, bool):
            raise ObservationError("dishonest_claim")
        if flag:
            raise ObservationError(code)

    return {
        "kind": "alh_role",
        "readable": True,
        "stored": False,
        "execution_contract": True,
        "world_engine": False,
        "marketplace": False,
        "hardware_agnostic": True,
        "subject_id": subject_id,
    }
