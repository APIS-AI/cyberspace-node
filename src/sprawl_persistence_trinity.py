class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_LAYERS = ("registry", "vault", "world", "settlement")


def _nonempty_text(value, code):
    if not isinstance(value, str) or value == "":
        raise ObservationError(code)


def _bool_flag(value):
    if not isinstance(value, bool):
        raise ObservationError("dishonest_claim")


def check_persistence_trinity(
    *,
    subject_id,
    layer,
    stores_payload_bytes=False,
    becomes_owner=False,
    canonical_ownership=False,
    hosts_payload=False,
    holds_sol=False,
    writes_balance=False,
    routes_sol=False,
):
    _nonempty_text(subject_id, "bad_subject")
    if layer not in _LAYERS:
        raise ObservationError("bad_layer")
    _bool_flag(stores_payload_bytes)
    _bool_flag(becomes_owner)
    _bool_flag(canonical_ownership)
    _bool_flag(hosts_payload)
    _bool_flag(holds_sol)
    _bool_flag(writes_balance)
    _bool_flag(routes_sol)
    if layer == "registry" and (stores_payload_bytes or hosts_payload):
        raise ObservationError("payload_bytes")
    if layer == "vault" and becomes_owner:
        raise ObservationError("becomes_owner")
    if layer == "world" and canonical_ownership:
        raise ObservationError("world_canonical")
    if layer == "world" and stores_payload_bytes:
        raise ObservationError("payload_bytes")
    if layer == "settlement" and hosts_payload:
        raise ObservationError("hosts_payload")
    if holds_sol:
        raise ObservationError("holds_sol")
    if writes_balance:
        raise ObservationError("writes_balance")
    if routes_sol:
        raise ObservationError("routes_sol")
    return {
        "kind": "persistence_trinity",
        "readable": True,
        "stored": False,
        "layer": layer,
        "subject_id": subject_id,
    }
