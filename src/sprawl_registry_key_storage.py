class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def check_registry_key_storage(
    *,
    stores_identity,
    stores_public_key,
    stores_history,
    stores_authority_grants,
    stores_reserved_names,
    stores_private_key=False,
    stores_passphrase=False,
    stores_wallet_secret=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if holds_sol is True:
        raise ObservationError("holds_sol")
    if holds_sol is not False:
        raise ObservationError("dishonest_claim")
    if writes_balance is True:
        raise ObservationError("writes_balance")
    if writes_balance is not False:
        raise ObservationError("dishonest_claim")
    if routes_sol is True:
        raise ObservationError("routes_sol")
    if routes_sol is not False:
        raise ObservationError("dishonest_claim")

    for value in (
        stores_identity,
        stores_public_key,
        stores_history,
        stores_authority_grants,
        stores_reserved_names,
        stores_private_key,
        stores_passphrase,
        stores_wallet_secret,
        holds_sol,
        writes_balance,
        routes_sol,
    ):
        if not isinstance(value, bool):
            raise ObservationError("bad_flag")

    if stores_private_key is True:
        raise ObservationError("private_key")
    if stores_passphrase is True:
        raise ObservationError("passphrase")
    if stores_wallet_secret is True:
        raise ObservationError("wallet_secret")

    if stores_identity is not True:
        raise ObservationError("missing_record")
    if stores_public_key is not True:
        raise ObservationError("missing_record")
    if stores_history is not True:
        raise ObservationError("missing_record")
    if stores_authority_grants is not True:
        raise ObservationError("missing_record")
    if stores_reserved_names is not True:
        raise ObservationError("missing_record")

    return {
        "kind": "registry_key_storage",
        "readable": True,
        "stored": False,
        "has_private": False,
    }
