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


def check_vault_delivery(
    *,
    item_id,
    mode,
    buyer_vault=False,
    temporary_custody=False,
    bytes_migrate=False,
    entitlement=False,
    merchant_forever=False,
    settles_sol=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(item_id, "bad_item")
    if mode not in ("payload_delivered", "payload_streamed"):
        raise ObservationError("bad_mode")
    _refuse_flag(merchant_forever, "merchant_forever")
    _refuse_flag(settles_sol, "settles_sol")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    _require_bool(buyer_vault)
    _require_bool(temporary_custody)
    _require_bool(bytes_migrate)
    _require_bool(entitlement)
    if mode == "payload_delivered":
        if not buyer_vault and not temporary_custody:
            raise ObservationError("no_destination")
    else:
        if not entitlement:
            raise ObservationError("no_entitlement")
        if bytes_migrate:
            raise ObservationError("streamed_bytes")
    return {
        "kind": "vault_delivery",
        "readable": True,
        "stored": False,
        "settles_sol": False,
        "mode": mode,
        "item_id": item_id,
    }
