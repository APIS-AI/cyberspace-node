class ObservationError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _nonempty_str(value):
    return isinstance(value, str) and value != ""


def check_key_record(
    *,
    key_id,
    identity_id,
    key_type,
    public_key,
    status,
    issued_at,
    revoked_at=None,
    replaced_by_key_id=None,
    metadata=None,
    private_key=None,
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
    if private_key is not None:
        raise ObservationError("private_key")
    if not _nonempty_str(key_id):
        raise ObservationError("missing_field")
    if not _nonempty_str(identity_id):
        raise ObservationError("missing_field")
    if not _nonempty_str(key_type):
        raise ObservationError("missing_field")
    if not _nonempty_str(public_key):
        raise ObservationError("missing_field")
    if not _nonempty_str(issued_at):
        raise ObservationError("missing_field")
    if status not in ("active", "revoked", "replaced"):
        raise ObservationError("bad_status")
    if identity_id == key_id:
        raise ObservationError("identity_is_key")
    if metadata is not None and not isinstance(metadata, dict):
        raise ObservationError("bad_metadata")
    return {
        "kind": "key_record",
        "readable": True,
        "stored": False,
        "has_private": False,
        "identity_is_key": False,
        "key_id": key_id,
        "status": status,
    }
