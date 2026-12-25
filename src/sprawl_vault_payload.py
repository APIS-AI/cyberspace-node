class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _refuse_flag(value, code):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")
    if value:
        raise ObservationError(code)


def check_vault_payload(
    *,
    record,
    durable=True,
    hot_forever=False,
    perfect_drm=False,
    lineage_routes_sol=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    if record not in (
        "ownership_claim",
        "inventory_record",
        "payload_reference",
        "payload_bytes",
    ):
        raise ObservationError("bad_record")
    if not isinstance(durable, bool):
        raise ObservationError("dishonest_claim")
    if record != "payload_bytes" and not durable:
        raise ObservationError("not_durable")
    _refuse_flag(hot_forever, "hot_forever")
    _refuse_flag(perfect_drm, "perfect_drm")
    _refuse_flag(lineage_routes_sol, "routes_sol")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "vault_payload",
        "readable": True,
        "stored": False,
        "drm": False,
        "record": record,
        "durable": durable,
    }
