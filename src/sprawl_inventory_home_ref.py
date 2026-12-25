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


_SHAPES = ("abstract", "uri", "provider", "vault_set", "alias")


def check_inventory_home_ref(
    *,
    subject_id,
    ref,
    shape="abstract",
    stores_payload_bytes=False,
    rewrites_identity=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(subject_id, "bad_subject")
    _nonempty_text(ref, "bad_ref")
    if shape not in _SHAPES:
        raise ObservationError("bad_shape")
    _refuse_flag(stores_payload_bytes, "payload_bytes")
    _refuse_flag(rewrites_identity, "identity_rewrite")
    _refuse_flag(holds_sol, "holds_sol")
    _refuse_flag(writes_balance, "writes_balance")
    _refuse_flag(routes_sol, "routes_sol")
    return {
        "kind": "inventory_home_ref",
        "readable": True,
        "stored": False,
        "identity_stable": True,
        "subject_id": subject_id,
        "ref": ref,
        "shape": shape,
    }
