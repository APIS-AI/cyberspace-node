class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _bool_flag(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def _require_true(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if not value:
        raise ObservationError(code)


def check_vault_nonloss(
    *,
    subject_id,
    exportable=True,
    self_host=False,
    user_chooses=True,
    world_only=False,
    trap_migration=False,
    apis_mandatory=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(subject_id, "bad_subject")
    _require_true(exportable, "not_exportable")
    _bool_flag(self_host)
    _bool_flag(user_chooses)
    _refuse_flag(world_only, "world_only")
    _refuse_flag(trap_migration, "trap_migration")
    _refuse_flag(apis_mandatory, "apis_mandatory")
    if not self_host and not user_chooses:
        raise ObservationError("no_choice")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "vault_nonloss",
        "readable": True,
        "stored": False,
        "portable": True,
        "apis_hosts_all": False,
        "subject_id": subject_id,
    }
