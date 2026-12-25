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


_VAULT_CLASSES = ("private", "merchant", "public_commercial", "partner")


def check_vault_class(
    *,
    vault_id,
    vault_class,
    forever_after_sale=False,
    becomes_owner=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(vault_id, "bad_vault")
    if not isinstance(vault_class, str) or vault_class not in _VAULT_CLASSES:
        raise ObservationError("bad_class")
    _refuse_flag(forever_after_sale, "merchant_forever")
    _refuse_flag(becomes_owner, "becomes_owner")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "vault_class",
        "readable": True,
        "stored": False,
        "owner": False,
        "vault_class": vault_class,
        "vault_id": vault_id,
    }
