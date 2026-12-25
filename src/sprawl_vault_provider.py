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


def check_vault_provider(
    *,
    provider_id,
    hosts_payload=True,
    explicit_custody=False,
    becomes_owner=False,
    transfers_without_authority=False,
    erases_history=False,
    remints=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(provider_id, "bad_provider")
    _bool_flag(hosts_payload)
    _bool_flag(explicit_custody)
    _refuse_flag(becomes_owner, "becomes_owner")
    _refuse_flag(transfers_without_authority, "unauthorized_transfer")
    _refuse_flag(erases_history, "silent_erase")
    _refuse_flag(remints, "remint")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "vault_provider",
        "readable": True,
        "stored": False,
        "owner": False,
        "provider_id": provider_id,
        "explicit_custody": explicit_custody,
    }
