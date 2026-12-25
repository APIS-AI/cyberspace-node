class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_key_rotation(
    *,
    identity_id,
    new_identity_id,
    prior_key_id,
    new_key_id,
    prior_status,
    current_key_id,
    private_uploaded=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    if (
        holds_sol is not False
        or writes_balance is not False
        or routes_sol is not False
    ):
        raise ObservationError("dishonest_claim")
    for value in (
        identity_id,
        new_identity_id,
        prior_key_id,
        new_key_id,
        current_key_id,
    ):
        if not isinstance(value, str) or value == "":
            raise ObservationError("missing_field")
    if new_identity_id != identity_id:
        raise ObservationError("identity_replaced")
    if new_key_id == prior_key_id:
        raise ObservationError("same_key")
    if prior_status not in ("revoked", "replaced"):
        raise ObservationError("prior_still_current")
    if current_key_id != new_key_id:
        raise ObservationError("missing_current")
    if private_uploaded is True:
        raise ObservationError("private_uploaded")
    return {
        "kind": "key_rotation",
        "readable": True,
        "stored": False,
        "identity_replaced": False,
        "ceremony_required": False,
        "identity_id": identity_id,
        "current_key_id": current_key_id,
    }
