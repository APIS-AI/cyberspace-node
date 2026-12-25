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


def _require_role(role):
    if role not in ("vault", "world"):
        raise ObservationError("bad_role")


def _check_canonical_home(role, canonical_home):
    if not isinstance(canonical_home, bool):
        raise ObservationError("dishonest_claim")
    if role == "world" and canonical_home:
        raise ObservationError("world_home")


def check_vault_role(
    *,
    vault_id,
    role,
    becomes_owner=False,
    canonical_home=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(vault_id, "bad_vault")
    _require_role(role)
    _refuse_flag(becomes_owner, "becomes_owner")
    _check_canonical_home(role, canonical_home)
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "vault_role",
        "readable": True,
        "stored": False,
        "owner": False,
        "role": role,
        "vault_id": vault_id,
    }
