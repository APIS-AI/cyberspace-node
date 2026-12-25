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


def _require_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if not value:
        raise ObservationError(code)


def _reason_text(value):
    if not isinstance(value, str):
        raise ObservationError("dishonest_claim")


def check_vault_migration(
    *,
    subject_id,
    records_exportable=True,
    payload_refs_exportable=True,
    rewrites_history=False,
    blocked=False,
    reason="",
    hostage=False,
    seamless_required=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(subject_id, "bad_subject")
    _require_flag(records_exportable, "not_exportable")
    _require_flag(payload_refs_exportable, "refs_not_exportable")
    _refuse_flag(rewrites_history, "rewrite_history")
    if not isinstance(blocked, bool):
        raise ObservationError("dishonest_claim")
    _reason_text(reason)
    if blocked and reason == "":
        raise ObservationError("silent_block")
    _refuse_flag(hostage, "hostage")
    _refuse_flag(seamless_required, "seamless_required")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "vault_migration",
        "readable": True,
        "stored": False,
        "legible": True,
        "hostage": False,
        "subject_id": subject_id,
        "blocked": blocked,
    }
